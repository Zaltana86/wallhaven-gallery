// .NET Framework 4.5+. The installed copy checks signatures. A detached
// copy under .update/ owns the transaction after the Python server exits.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

internal static class Updater
{
    private static readonly JavaScriptSerializer Json = new JavaScriptSerializer();
    private static readonly StringComparer Names = StringComparer.OrdinalIgnoreCase;
    private static string root, work, pending;

    private class Release
    {
        public string version { get; set; }
        public Dictionary<string, Package> packages { get; set; }
    }

    private class Package
    {
        public string file { get; set; }
        public long size { get; set; }
        public string sha256 { get; set; }
    }

    private class Build
    {
        public string version { get; set; }
        public string kind { get; set; }
        public string[] files { get; set; }

        public HashSet<string> Inventory()
        {
            Require(kind == "portable");
            var set = new HashSet<string>(Names);
            foreach (string name in files)
            {
                Target(name);
                Require(set.Add(name));
            }
            Require(set.IsSupersetOf(new[] { "build-info.json", "Updater.exe", "run-serve.exe",
                                            "python/pythonw.exe", "wallhaven/wall_serve.py" }));
            return set;
        }
    }

    // The journal is durable before changing any installed file. A backup
    // exists only if a managed file was moved out of the installation.
    private class Journal
    {
        public string id { get; set; }
        public string[] paths { get; set; }
        public bool[] existed { get; set; }

        [ScriptIgnore]
        public string Folder { get { return Path.Combine(work, "txn-" + id); } }
        public string Backup(int i) { return Path.Combine(Folder, "old" + i); }
        public string Stage(int i) { return Path.Combine(Folder, "new" + i); }

        public void Clean()
        {
            // Only our numbered artifacts. Never recurse over user content.
            try
            {
                for (int i = 0; i < paths.Length; i++)
                {
                    File.Delete(Stage(i));
                    File.Delete(Backup(i));
                }
                Directory.Delete(Folder);
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    private static void Require(bool ok)
    {
        if (!ok) throw new InvalidDataException("Invalid update");
    }

    private static void NoLink(string path)
    {
        try { Require((File.GetAttributes(path) & FileAttributes.ReparsePoint) == 0); }
        catch (FileNotFoundException) { }
        catch (DirectoryNotFoundException) { }
    }

    // Inventories alone cannot authorize writes to configuration, pictures,
    // account state or browser profiles. Only shipped program paths are valid.
    private static readonly Regex Managed = new Regex(
        @"\A(?:build-info\.json|Updater\.exe|update-public\.xml|run-serve\.exe|" +
        @"run-(?:login|wallhaven|serve)\.cmd|Manual-(?:EN|ZH)\.(?:pdf|md)|" +
        @"LICENSE\.txt|THIRD_PARTY_NOTICES\.md|requirements\.txt|config\.example\.json|" +
        @"wallhaven/(?:common/)?[\w-]+\.(?:py|ps1)|wallhaven/web/(?:[\w-]+\.(?:css|js)|tag_categories\.json)|" +
        @"python/[\w./+-]+)\z", RegexOptions.CultureInvariant);
    private static readonly Regex Device = new Regex(
        @"\A(?:con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\.|\z)", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    private static string Target(string name)
    {
        Require(Managed.IsMatch(name));
        string path = root;
        foreach (string part in name.Split('/'))
        {
            Require(part.Length != 0 && !part.EndsWith(".") && !Device.IsMatch(part));
            path = Path.Combine(path, part);
            NoLink(path);
        }
        return path;
    }

    private static Release Verify()
    {
        byte[] manifest = File.ReadAllBytes(Path.Combine(work, "update.json"));
        byte[] signature = File.ReadAllBytes(Path.Combine(work, "update.json.sig"));
        using (var rsa = new RSACryptoServiceProvider(new CspParameters(24)))
        {
            rsa.PersistKeyInCsp = false;
            rsa.FromXmlString(File.ReadAllText(Target("update-public.xml")));
            Require(rsa.PublicOnly && rsa.KeySize >= 2048 && rsa.VerifyData(manifest, "SHA256", signature));
        }
        return Json.Deserialize<Release>(new UTF8Encoding(false, true).GetString(manifest));
    }

    private static void StagePackage(Release release, Journal journal)
    {
        var old = Json.Deserialize<Build>(File.ReadAllText(Target("build-info.json")));
        var before = old.Inventory();
        string version = release.version;
        Require(Regex.IsMatch(version, @"\A[0-9]+\.[0-9]+\.[0-9]+\z") &&
                new Version(version) > new Version(old.version));
        string stem = "wallhaven-gallery-" + version + "-portable";
        Package expected = release.packages["portable"];
        Require(expected.file == stem + ".zip");

        // Hash and unpack the same read-only handle. Do not trust an archive
        // path or a destination directory supplied by the UI.
        using (var stream = File.OpenRead(Path.Combine(work, "package.zip")))
        using (var sha = SHA256.Create())
        {
            Require(stream.Length == expected.size);
            string hash = BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "");
            Require(Names.Equals(hash, expected.sha256));
            stream.Position = 0;
            using (var zip = new ZipArchive(stream, ZipArchiveMode.Read))
            {
                var entries = new Dictionary<string, ZipArchiveEntry>(Names);
                foreach (var entry in zip.Entries)
                {
                    Require(entry.FullName.StartsWith(stem + "/", StringComparison.Ordinal));
                    string name = entry.FullName.Substring(stem.Length + 1);
                    if (name != "config.json") entries.Add(name, entry);
                }
                Build next;
                using (var reader = new StreamReader(entries["build-info.json"].Open()))
                    next = Json.Deserialize<Build>(reader.ReadToEnd());
                Require(next.version == version);
                var after = next.Inventory();
                Require(after.SetEquals(entries.Keys));
                if (after.Contains("update-public.xml"))
                {
                    using (var reader = new StreamReader(entries["update-public.xml"].Open()))
                        Require(reader.ReadToEnd().Trim() == File.ReadAllText(Target("update-public.xml")).Trim());
                }
                journal.paths = before.Union(after, Names).Where(x => x != "update-public.xml").ToArray();
                journal.existed = new bool[journal.paths.Length];
                for (int i = 0; i < journal.paths.Length; ++i)
                {
                    string name = journal.paths[i];
                    string path = Target(name);
                    bool exists = journal.existed[i] = File.Exists(path);
                    Require(!Directory.Exists(path) && (!exists || before.Contains(name)));
                    if (!after.Contains(name)) continue;
                    using (var input = entries[name].Open())
                    using (var output = File.Open(journal.Stage(i), FileMode.CreateNew, FileAccess.Write))
                    {
                        input.CopyTo(output);
                        Require(output.Length == entries[name].Length);
                    }
                }
            }
        }
    }

    private static void Apply(Journal journal)
    {
        string temp = Path.Combine(journal.Folder, "journal");
        using (var output = File.Open(temp, FileMode.CreateNew, FileAccess.Write))
        {
            byte[] data = Encoding.UTF8.GetBytes(Json.Serialize(journal));
            output.Write(data, 0, data.Length);
            output.Flush(true);
        }
        File.Move(temp, pending);
        for (int i = 0; i < journal.paths.Length; ++i)
        {
            string path = Target(journal.paths[i]);
            string stage = journal.Stage(i);
            if (!File.Exists(stage))
            {
                if (journal.existed[i]) File.Move(path, journal.Backup(i));
                continue;
            }
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            if (journal.existed[i]) File.Replace(stage, path, journal.Backup(i));
            else File.Move(stage, path);
        }
    }

    private static void Restore()
    {
        if (!File.Exists(pending)) return;
        Journal journal = Json.Deserialize<Journal>(File.ReadAllText(pending));
        Require(Regex.IsMatch(journal.id, @"\A[a-f0-9]{32}\z") && journal.paths.Length == journal.existed.Length);
        NoLink(journal.Folder);
        for (int i = journal.paths.Length - 1; i >= 0; --i)
        {
            string path = Target(journal.paths[i]);
            string saved = journal.Backup(i);
            NoLink(saved);
            if (File.Exists(saved))
            {
                if (File.Exists(path)) File.Replace(saved, path, null);
                else File.Move(saved, path);
            }
            else if (!journal.existed[i] && !File.Exists(journal.Stage(i))) File.Delete(path);
        }
        File.Delete(pending);
        journal.Clean();
    }

    private static Process Start(string program, string args)
    {
        return Process.Start(new ProcessStartInfo(Target(program), args) {
            WorkingDirectory = root, UseShellExecute = false, CreateNoWindow = true
        });
    }

    private static void CheckStartup()
    {
        string health = Path.Combine(work, "healthy");
        File.Delete(health);
        string nonce = Guid.NewGuid().ToString("N");
        using (Process server = Start("python/pythonw.exe", @"wallhaven\wall_serve.py --update-health " + nonce))
        {
            try
            {
                var timer = Stopwatch.StartNew();
                while (timer.Elapsed.TotalSeconds < 120 && !server.WaitForExit(150))
                {
                    if (File.Exists(health) && File.ReadAllText(health).Trim() == nonce)
                    {
                        File.Delete(health);
                        File.Delete(pending);
                        return;
                    }
                }
                throw new IOException("Health check failed");
            }
            catch
            {
                if (!server.HasExited) { server.Kill(); server.WaitForExit(); }
                throw;
            }
        }
    }

    private static void WaitForParent(int pid)
    {
        Process parent;
        try { parent = Process.GetProcessById(pid); }
        catch (ArgumentException) { return; }
        using (parent) Require(parent.WaitForExit(60000));
    }

    private static int Main(string[] args)
    {
        try
        {
            var location = new DirectoryInfo(AppDomain.CurrentDomain.BaseDirectory);
            bool verify = args.Length == 1 && args[0] == "verify";
            if (!verify)
                Require(location.Name == ".update" && ((args.Length == 4 && args[0] == "install") ||
                        (args.Length == 2 && args[0] == "recover")));
            root = (verify ? location : location.Parent).FullName;
            work = Path.Combine(root, ".update");
            pending = Path.Combine(work, "pending.json");
            NoLink(work);
            if (verify) { Require(Verify() != null); return 0; }

            using (File.Open(Path.Combine(work, "lock"), FileMode.OpenOrCreate, FileAccess.Write, FileShare.None))
            {
                WaitForParent(int.Parse(args[1]));
                if (!File.Exists(pending) && args[0] == "install")
                {
                    Journal journal = new Journal { id = Guid.NewGuid().ToString("N"), paths = new string[0] };
                    try
                    {
                        Directory.CreateDirectory(journal.Folder);
                        var release = Verify();
                        Require(release.version == args[2] && release.packages["portable"].sha256 == args[3]);
                        using (File.Open(Path.Combine(work, "sessions"), FileMode.OpenOrCreate,
                                         FileAccess.Write, FileShare.None))
                        {
                            StagePackage(release, journal);
                            Apply(journal);
                        }
                        CheckStartup();
                        journal.Clean();
                        try { File.Delete(Path.Combine(work, "package.zip")); }
                        catch (IOException) { }
                        catch (UnauthorizedAccessException) { }
                        return 0;
                    }
                    catch (Exception)
                    {
                        if (!File.Exists(pending)) journal.Clean();
                    }
                }
                Restore();
                File.WriteAllText(Path.Combine(work, "rollback"), "1");
            }
            using (Start("run-serve.exe", "")) { }
            return args[0] == "recover" ? 0 : 1;
        }
        catch (Exception)
        {
            // Preserve the journal on a failed recovery. Launching a partially
            // updated runtime would be unsafe. The launcher can retry later.
            return 2;
        }
    }
}

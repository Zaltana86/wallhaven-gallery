using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("wallhaven-gallery launcher")]
[assembly: System.Reflection.AssemblyDescription("Starts wall_serve.py with pythonw.exe (no console window).")]
[assembly: System.Reflection.AssemblyVersion("1.0.0.0")]

namespace WallhavenGalleryLauncher
{
    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
            try
            {
                string baseDir = AppDomain.CurrentDomain.BaseDirectory;
                // A failed/interrupted transaction may leave Python itself
                // unavailable. Recover first, even before probing the script.
                string work = Path.Combine(baseDir, ".update");
                if (File.Exists(Path.Combine(work, "pending.json")))
                {
                    if ((File.GetAttributes(work) & FileAttributes.ReparsePoint) != 0)
                        throw new IOException("Cannot recover through a linked update directory.");
                    Process.Start(new ProcessStartInfo(Path.Combine(work, "Updater.exe"),
                        "recover " + Process.GetCurrentProcess().Id) {
                        UseShellExecute = false, WorkingDirectory = baseDir, CreateNoWindow = true
                    });
                    return 0;
                }
                string script = Path.Combine(baseDir, @"wallhaven\wall_serve.py");
                if (!File.Exists(script))
                {
                    MessageBox.Show(
                        "wallhaven\\wall_serve.py was not found. Please extract the whole zip again.",
                        "wallhaven-gallery", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    return 1;
                }

                // Portable build: python\pythonw.exe
                // Slim build: .venv\Scripts\pythonw.exe (created by setup.cmd)
                string pyw = Path.Combine(baseDir, @"python\pythonw.exe");
                if (!File.Exists(pyw))
                {
                    pyw = Path.Combine(baseDir, @".venv\Scripts\pythonw.exe");
                }
                if (!File.Exists(pyw))
                {
                    MessageBox.Show(
                        "The Python runtime was not found.\r\n\r\n" +
                        "Slim package: double-click setup.cmd first.\r\n" +
                        "Portable package: extract the whole zip again (do not copy only some files).",
                        "wallhaven-gallery", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    return 1;
                }

                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = pyw;
                psi.Arguments = QuoteArg(script) + BuildExtraArguments(args);
                psi.WorkingDirectory = baseDir;
                // UseShellExecute=true: pythonw.exe is launched detached from this launcher,
                // so it does not inherit the caller's stdout/stderr handles.
                psi.UseShellExecute = true;
                psi.WindowStyle = ProcessWindowStyle.Hidden;
                Process.Start(psi);
                return 0;
            }
            catch (Exception ex)
            {
                try
                {
                    MessageBox.Show(
                        "Failed to start wallhaven-gallery:\r\n" + ex.Message,
                        "wallhaven-gallery", MessageBoxButtons.OK, MessageBoxIcon.Error);
                }
                catch { }
                return 1;
            }
        }

        private static string BuildExtraArguments(string[] args)
        {
            StringBuilder sb = new StringBuilder();
            foreach (string a in args)
            {
                sb.Append(' ');
                sb.Append(QuoteArg(a));
            }
            return sb.ToString();
        }

        private static string QuoteArg(string a)
        {
            if (a.Length == 0) return "\"\"";
            if (a.IndexOfAny(new char[] { ' ', '\t', '\"' }) < 0) return a;
            StringBuilder sb = new StringBuilder();
            sb.Append('"');
            int backslashes = 0;
            foreach (char c in a)
            {
                if (c == '\\')
                {
                    backslashes++;
                }
                else if (c == '"')
                {
                    sb.Append('\\', backslashes * 2 + 1);
                    sb.Append('"');
                    backslashes = 0;
                }
                else
                {
                    if (backslashes > 0)
                    {
                        sb.Append('\\', backslashes);
                        backslashes = 0;
                    }
                    sb.Append(c);
                }
            }
            if (backslashes > 0)
            {
                sb.Append('\\', backslashes * 2);
            }
            sb.Append('"');
            return sb.ToString();
        }
    }
}

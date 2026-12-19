# Rotate the desktop background with the built-in Windows slideshow.
# Runs inside Windows Explorer's personalization machinery, so it keeps
# rotating after this program exits.
#
# ASCII only: PowerShell 5.1 reads BOM-less .ps1 as ANSI, non-ASCII breaks parsing.
#
#   -Folder <folder> -Seconds 30   point the slideshow at this folder, 30s per image
#   -Single <folder>\a.jpg         set one static wallpaper (this turns slideshow off)
#   -Status                       print current state
param(
  [string]$Folder,
  [string]$Single,
  [switch]$Status,
  [int]$Seconds = 30
)

$ErrorActionPreference = 'Stop'

$cs = @'
using System;
using System.Runtime.InteropServices;

[ComImport, Guid("B92B56A9-8B55-4E14-9A89-0199BBB6F93B"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IDesktopWallpaper
{
    void SetWallpaper([MarshalAs(UnmanagedType.LPWStr)] string monitorID, [MarshalAs(UnmanagedType.LPWStr)] string wallpaper);
    [return: MarshalAs(UnmanagedType.LPWStr)]
    string GetWallpaper([MarshalAs(UnmanagedType.LPWStr)] string monitorID);
    [return: MarshalAs(UnmanagedType.LPWStr)]
    string GetMonitorDevicePathAt(uint monitorIndex);
    uint GetMonitorDevicePathCount();
    void GetMonitorRECT([MarshalAs(UnmanagedType.LPWStr)] string monitorID, out RECT displayRect);
    void SetBackgroundColor(uint color);
    uint GetBackgroundColor();
    void SetPosition(int position);
    int GetPosition();
    void SetSlideshow(IShellItemArray items);
    void GetSlideshow(out IShellItemArray items);
    void SetSlideshowOptions(int options, uint slideshowTick);
    void GetSlideshowOptions(out int options, out uint slideshowTick);
    void AdvanceSlideshow([MarshalAs(UnmanagedType.LPWStr)] string monitorID, int direction);
    int GetStatus();
    void Enable(bool enable);
}

[StructLayout(LayoutKind.Sequential)]
public struct RECT { public int left, top, right, bottom; }

[ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IShellItem
{
    void BindToHandler(IntPtr pbc, ref Guid bhid, ref Guid riid, out IntPtr ppv);
    void GetParent(out IShellItem ppsi);
    void GetDisplayName(uint sigdnName, out IntPtr ppszName);
    void GetAttributes(uint sfgaoMask, out uint psfgaoAttribs);
    void Compare(IShellItem psi, uint hint, out int piOrder);
}

[ComImport, Guid("B63EA76D-1F85-456F-A19C-48159EFA858B"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IShellItemArray
{
    void BindToHandler(IntPtr pbc, ref Guid bhid, ref Guid riid, out IntPtr ppvOut);
    void GetPropertyStore(int flags, ref Guid riid, out IntPtr ppv);
    void GetPropertyDescriptionList(IntPtr keyType, ref Guid riid, out IntPtr ppv);
    void GetAttributes(int attribFlags, uint sfgaoMask, out uint psfgaoAttribs);
    uint GetCount();
    void GetItemAt(uint dwIndex, out IShellItem ppsi);
    void EnumItems(out IntPtr ppenumShellItems);
}

public static class WpSlideshow
{
    [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void SHCreateItemFromParsingName(string path, IntPtr pbc, ref Guid riid, out IShellItem item);

    [DllImport("shell32.dll", PreserveSig = false)]
    static extern void SHCreateShellItemArrayFromShellItem(IShellItem psi, ref Guid riid, out IShellItemArray array);

    static IDesktopWallpaper Create()
    {
        var t = Type.GetTypeFromCLSID(new Guid("C2CF3110-460E-4fc1-B9D0-8A1C0C9CC4BD"));
        return (IDesktopWallpaper)Activator.CreateInstance(t);
    }

    public static int Start(string folder, int seconds)
    {
        var w = Create();
        Guid itemIid = typeof(IShellItem).GUID;
        IShellItem item;
        SHCreateItemFromParsingName(folder, IntPtr.Zero, ref itemIid, out item);

        Guid arrIid = typeof(IShellItemArray).GUID;
        IShellItemArray arr;
        SHCreateShellItemArrayFromShellItem(item, ref arrIid, out arr);

        w.SetSlideshow(arr);
        w.SetSlideshowOptions(1, (uint)(seconds * 1000));
        w.Enable(true);
        return w.GetStatus();
    }

    public static int Single(string path)
    {
        var w = Create();
        w.SetWallpaper(null, path);
        w.Enable(true);
        return w.GetStatus();
    }

    public static string Info()
    {
        var w = Create();
        int opt;
        uint tick;
        w.GetSlideshowOptions(out opt, out tick);
        return w.GetStatus() + " " + opt + " " + tick;
    }
}
'@

try {
  Add-Type -TypeDefinition $cs -Language CSharp

  if ($Status -or (-not $Folder -and -not $Single)) {
    $parts = [WpSlideshow]::Info().Split(' ')
    Write-Output ("ok=True status=" + $parts[0] + " shuffle=" + $parts[1] + " tick=" + $parts[2])
    exit 0
  }

  if ($Single) {
    $st = [WpSlideshow]::Single($Single)
    Write-Output ("ok=True mode=single status=" + $st)
    exit 0
  }

  if (-not (Test-Path -LiteralPath $Folder)) { throw "folder not found" }
  $st = [WpSlideshow]::Start($Folder, $Seconds)
  Write-Output ("ok=True mode=slideshow status=" + $st + " tick=" + ($Seconds * 1000))
} catch {
  $msg = $_.Exception.Message -replace "`r|`n", " "
  Write-Output ("err=" + $msg)
}

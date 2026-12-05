# night155_calibre_reader.ps1 — Night 155：用 Calibre ebook-viewer 真机打开 EPUB 并截图（只读，不改 EPUB）。
# 用法: powershell -ExecutionPolicy Bypass -File tools\night155_calibre_reader.ps1 -Viewer <ebook-viewer.exe> -Epub <epub> [-OpenAt "toc:第3条"] -Tag calibre_a
# 产物: eval\n155_reader_<tag>_NN_<step>.png（不提交）+ stdout 文字记录
param(
    [Parameter(Mandatory=$true)][string]$Viewer,
    [Parameter(Mandatory=$true)][string]$Epub,
    [string]$OpenAt = "",
    [string]$Tag = "calibre",
    [string]$OutDir = "",
    [int]$ClickToc = 0   # >0：打开目录面板后鼠标点击第 N 条（验证可点与跳转）
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public struct RECTN155 { public int Left, Top, Right, Bottom; }
public static class N155Win {
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECTN155 r);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
  public static void LeftClick(int x, int y) { SetCursorPos(x, y); System.Threading.Thread.Sleep(150); mouse_event(2, 0, 0, 0, UIntPtr.Zero); System.Threading.Thread.Sleep(80); mouse_event(4, 0, 0, 0, UIntPtr.Zero); }
}
"@
if (-not $OutDir) { $OutDir = Join-Path (Split-Path -Parent (Split-Path -Parent $PSCommandPath)) "eval" }
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
$script:n = 0
function Shot([string]$step) {
    $script:n++
    $name = "n155_reader_{0}_{1:D2}_{2}.png" -f $Tag, $script:n, $step
    $path = Join-Path $OutDir $name
    $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    "  shot -> $path ($($b.Width)x$($b.Height))"
}
function Focus {
    try { $null = $ws.AppActivate($p.Id) } catch {}
    Start-Sleep -Milliseconds 300
}
$ws = New-Object -ComObject WScript.Shell
function Wait-Window($p, $sec) {
    $t = 0
    while ($t -lt $sec) {
        $p.Refresh()
        if ($p.MainWindowHandle -ne [IntPtr]::Zero) { return $true }
        Start-Sleep -Milliseconds 500; $t += 0.5
    }
    return $false
}

"Epub: $Epub ($((Get-Item $Epub).Length) bytes)"
"Viewer: $Viewer"
if ($OpenAt) { "OpenAt: $OpenAt" }
$argList = @("--raise-window")
if ($OpenAt) { $argList += "--open-at=$OpenAt" }
$argList += $Epub
$p = Start-Process -FilePath $Viewer -ArgumentList $argList -PassThru
"pid: $($p.Id)"
if (-not (Wait-Window $p 40)) { "ERROR: viewer window did not appear in 40s"; try { $p.Kill() } catch {}; exit 2 }
Start-Sleep -Seconds 5
$p.Refresh()
"window title: $($p.MainWindowTitle)"
"process: $($p.ProcessName) version $((Get-Item $Viewer).VersionInfo.ProductVersion)"
"[1] open"
Shot "open"
if ($ClickToc -gt 0) {
    Focus; [System.Windows.Forms.SendKeys]::SendWait("^t")
    Start-Sleep -Seconds 2
    $p.Refresh()
    $r = New-Object RECTN155
    [N155Win]::GetWindowRect($p.MainWindowHandle, [ref]$r) | Out-Null
    $x = $r.Left + 29; $y = $r.Top + 57 + 23 * ($ClickToc - 1)
    "  window rect: $($r.Left),$($r.Top),$($r.Right),$($r.Bottom) -> click ($x,$y) for TOC entry $ClickToc"
    [N155Win]::LeftClick($x, $y)
    Start-Sleep -Seconds 2
    "[1b] after clicking TOC entry $ClickToc"
    Shot "tocclick$ClickToc"
}
# 翻页：Space = 下一页（Calibre 阅读器默认键）
Focus; [System.Windows.Forms.SendKeys]::SendWait(" ")
Start-Sleep -Seconds 2
"[2] next page (Space)"
Shot "next1"
Focus; [System.Windows.Forms.SendKeys]::SendWait(" ")
Start-Sleep -Seconds 2
"[3] next page (Space)"
Shot "next2"
# 回翻：PageUp = 上一屏（手册默认键；Backspace 不是默认键）
Focus; [System.Windows.Forms.SendKeys]::SendWait("{PGUP}")
Start-Sleep -Seconds 2
"[4] previous screen-full (PageUp)"
Shot "prev1"
# 目录面板：Ctrl+T（手册：Toggle Table of Contents）
Focus; [System.Windows.Forms.SendKeys]::SendWait("^t")
Start-Sleep -Seconds 2
"[5] table of contents panel (Ctrl+T)"
Shot "toc"
Focus; [System.Windows.Forms.SendKeys]::SendWait("^t")
Start-Sleep -Seconds 1
"[6] after closing TOC (Ctrl+T)"
Shot "tocclosed"
# 分页模式内滚动：ArrowDown = 按整屏前进（手册）
Focus; [System.Windows.Forms.SendKeys]::SendWait("{DOWN}")
Start-Sleep -Milliseconds 800
"[7] paged-mode scroll (ArrowDown)"
Shot "scroll"
# 流动模式：Ctrl+M 切到 flow，再 ArrowDown 滚动，再切回
Focus; [System.Windows.Forms.SendKeys]::SendWait("^m")
Start-Sleep -Seconds 2
"[8] flow mode (Ctrl+M)"
Shot "flow"
Focus; [System.Windows.Forms.SendKeys]::SendWait("{DOWN}")
Start-Sleep -Milliseconds 600
Focus; [System.Windows.Forms.SendKeys]::SendWait("{DOWN}")
Start-Sleep -Seconds 1
"[9] flow-mode scroll (ArrowDown x2)"
Shot "flowscroll"
Focus; [System.Windows.Forms.SendKeys]::SendWait("^m")
Start-Sleep -Seconds 1
try { $p.CloseMainWindow() | Out-Null; Start-Sleep -Seconds 2 } catch {}
if (-not $p.HasExited) { try { $p.Kill() } catch {} }
"done"

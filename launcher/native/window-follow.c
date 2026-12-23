// Borderless window that fills whichever monitor the player drags it to: window-follow.exe <window class> <x> <y>
// x, y = a point on the monitor to begin with. The game runs in its own windowed mode, because in borderless mode
// GTA V pins its window to one monitor. A window left outside every monitor (cable pulled out) goes to the main one.
#include <windows.h>
#include <string.h>
#include <wchar.h>

static HWND wait_for(const wchar_t *name, DWORD ms) {
    HWND w;
    for (DWORD start = GetTickCount(); !(w = FindWindowW(name, NULL)) && GetTickCount() - start < ms;) Sleep(200);
    return w;
}

static void follow(HWND w, HMONITOR first) {
    RECT last = {0}, now;
    int rest = 0;
    for (; IsWindow(w); Sleep(100)) {
        if (!IsWindowVisible(w) || IsIconic(w) || !GetWindowRect(w, &now)) continue;
        rest = memcmp(&now, &last, sizeof now) ? 0 : rest + 1;
        last = now;
        if (rest < 5) continue;  // Half a second without movement: the player let go.
        LONG style = GetWindowLongW(w, GWL_STYLE);
        LONG bare = (style & ~(WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX)) | WS_POPUP;
        MONITORINFO m = {sizeof m};
        if (!GetMonitorInfoW(first ? first : MonitorFromWindow(w, MONITOR_DEFAULTTOPRIMARY), &m)) {
            first = NULL;
            continue;
        }
        first = NULL;
        if (style == bare && !memcmp(&now, &m.rcMonitor, sizeof now)) continue;
        if (style != bare) SetWindowLongW(w, GWL_STYLE, bare);
        SetWindowPos(w, NULL, m.rcMonitor.left, m.rcMonitor.top, m.rcMonitor.right - m.rcMonitor.left,
                     m.rcMonitor.bottom - m.rcMonitor.top, SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED);
        rest = 0;
    }
}

int wmain(int argc, wchar_t **argv) {
    if (argc < 4) return 1;
    POINT p = {_wtoi(argv[2]), _wtoi(argv[3])};
    HMONITOR first = MonitorFromPoint(p, MONITOR_DEFAULTTOPRIMARY);
    HWND w = wait_for(argv[1], 240000);
    for (; w; w = wait_for(argv[1], 10000)) { follow(w, first); first = NULL; }  // Some games replace their window.
    return 0;
}

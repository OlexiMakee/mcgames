// window-place.exe <program.exe> <x> <y>: puts the window of that running game on the monitor at x, y and leaves.
// For games without a monitor setting of their own; window-follow.c is for games that need more than that.
#include <windows.h>
#include <wchar.h>

// The biggest visible window of the program with this name; a game shows small ones before its own.
struct search { const wchar_t *exe; HWND best; LONG area; };

static BOOL CALLBACK consider(HWND w, LPARAM found) {
    struct search *s = (struct search *)found;
    RECT r;
    wchar_t path[1024];
    DWORD pid = 0, n = 1024;
    if (!IsWindowVisible(w) || IsIconic(w) || GetWindow(w, GW_OWNER) || !GetWindowRect(w, &r)) return TRUE;
    LONG width = r.right - r.left, height = r.bottom - r.top;
    if (width < 320 || height < 240 || width * height <= s->area) return TRUE;
    GetWindowThreadProcessId(w, &pid);
    HANDLE p = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    if (!p) return TRUE;
    BOOL known = QueryFullProcessImageNameW(p, 0, path, &n);
    CloseHandle(p);
    const wchar_t *name = known ? wcsrchr(path, L'\\') : NULL;
    if (name && !_wcsicmp(name + 1, s->exe)) { s->best = w; s->area = width * height; }
    return TRUE;
}

// The window is put on the monitor once and then left alone. A window that filled its old monitor
// fills the new one. Ends when the window has rested there for 15 seconds, when the game keeps pulling it back, or a
// minute after the last window was gone: a game may close its first window long before it shows the next.
static int place(const wchar_t *exe, HMONITOR target) {
    MONITORINFO to = {sizeof to}, from = {sizeof from};
    int moves = 0, rest = 0, gone = 0;
    if (!GetMonitorInfoW(target, &to)) return 1;
    for (DWORD start = GetTickCount(); GetTickCount() - start < 180000 && rest < 60 && gone < 240; Sleep(250)) {
        struct search s = {exe, NULL, 0};
        EnumWindows(consider, (LPARAM)&s);
        if (!s.best) { rest = 0; gone++; continue; }
        gone = 0;
        HMONITOR now = MonitorFromWindow(s.best, MONITOR_DEFAULTTOPRIMARY);
        if (now == target) { rest++; continue; }
        if (++moves > 12) return 2;
        rest = 0;
        RECT r, m = to.rcMonitor;
        if (!GetWindowRect(s.best, &r) || !GetMonitorInfoW(now, &from)) continue;
        LONG w = r.right - r.left, h = r.bottom - r.top, mw = m.right - m.left, mh = m.bottom - m.top;
        BOOL full = r.left <= from.rcMonitor.left && r.top <= from.rcMonitor.top &&
                    r.right >= from.rcMonitor.right && r.bottom >= from.rcMonitor.bottom;
        if (full || w > mw) w = mw;
        if (full || h > mh) h = mh;
        SetWindowPos(s.best, NULL, m.left + (mw - w) / 2, m.top + (mh - h) / 2, w, h, SWP_NOZORDER | SWP_NOACTIVATE);
        Sleep(750);
    }
    return rest < 60;
}

int wmain(int argc, wchar_t **argv) {
    if (argc < 4) return 1;
    POINT p = {_wtoi(argv[2]), _wtoi(argv[3])};
    return place(argv[1], MonitorFromPoint(p, MONITOR_DEFAULTTOPRIMARY));
}

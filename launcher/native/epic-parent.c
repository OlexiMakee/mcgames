// EpicGamesLauncher.exe: starts the program given as the first argument and stays its parent until it ends.
// Rockstar's launcher accepts an Epic game only from a parent with this name; ownership is still checked with Epic.
#include <windows.h>
#include <wchar.h>
int WINAPI wWinMain(HINSTANCE a, HINSTANCE b, PWSTR c, int d) {
    static wchar_t cmd[32768], dir[MAX_PATH];
    const wchar_t *p = GetCommandLineW(), *exe, *end;
    if (*p == L'"') { p = wcschr(p + 1, L'"'); if (!p) return 1; p++; } else while (*p && *p != L' ') p++;
    while (*p == L' ') p++;
    if (!*p || wcslen(p) > 32000) return 1;
    wcscpy(cmd, p);
    exe = *p == L'"' ? p + 1 : p;
    end = *p == L'"' ? wcschr(exe, L'"') : wcschr(exe, L' ');
    if (!end) end = exe + wcslen(exe);
    if (end - exe >= MAX_PATH) return 1;
    wcsncpy(dir, exe, end - exe);
    wchar_t *slash = wcsrchr(dir, L'\\');
    if (slash) *slash = 0;
    STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi;
    if (!CreateProcessW(NULL, cmd, NULL, NULL, TRUE, 0, NULL, slash ? dir : NULL, &si, &pi)) return 1;
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 0; GetExitCodeProcess(pi.hProcess, &code);
    return code;
}

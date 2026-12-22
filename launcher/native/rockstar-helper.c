// Starts the real SocialClubHelper with --in-process-gpu: no translator here can draw into another process's window.
#include <windows.h>
#include <wchar.h>
int WINAPI wWinMain(HINSTANCE a, HINSTANCE b, PWSTR c, int d) {
    static wchar_t path[MAX_PATH + 16], cmd[32768];
    GetModuleFileNameW(NULL, path, MAX_PATH);
    wcscpy(wcsrchr(path, L'.'), L"_real.exe");
    const wchar_t *rest = GetCommandLineW();
    if (*rest == L'"') { rest = wcschr(rest + 1, L'"'); rest = rest ? rest + 1 : L""; }
    else { const wchar_t *e = wcsstr(rest, L".exe"); rest = e ? e + 4 : L""; }
    if (wcslen(rest) + wcslen(path) + 40 > 32767) return 1;
    swprintf(cmd, 32768, L"\"%ls\"%ls --in-process-gpu", path, rest);
    STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi;
    if (!CreateProcessW(path, cmd, NULL, NULL, TRUE, 0, NULL, NULL, &si, &pi)) return 1;
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 0; GetExitCodeProcess(pi.hProcess, &code);
    return code;
}

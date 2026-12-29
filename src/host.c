/* Walt Disney World Quest: Magical Racing Tour, Windows version (UK, 2000): static recompilation host.
 *
 * WDWRacing.exe is mapped at its own base and its code, translated to C, runs in this 32-bit process
 * on pcrecomp's runtime/native32. DirectDraw, Direct3D 7, DirectSound, DirectInput and the game's own
 * film DLL are called as themselves. This file answers what the program asks of a machine from 2000:
 * the installer's registry key, the Windows version, the processor speed and the game disc in a drive.
 * docs/bringup.md has each of these with its address and the evidence.
 *
 * Modelled on the host of sp00nznet/hellbender (MIT, see NOTICE). No game data and no translated code here.
 * SPDX-License-Identifier: Apache-2.0 (with the project's AI Attribution Addendum)
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <mmsystem.h>
#include <dbghelp.h>
#include <ddraw.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "native32.h"
#include "recomp_trace.h"

#define EXE_NAME   "WDWRacing.exe"
#define EXE_BASE   0x00400000u
#define ARG(n)     MEM32(g_esp + 4 + 4 * (n))
#define TEXT_AT(p) ((const char *)(uintptr_t)(p))

/* Addresses in the UK executable of 10 November 2000 */
#define FN_CPU_HZ        0x004302A0u   /* times ten million divisions, returns the clock in Hz */
#define FN_PAD_PROCESS   0x00421C40u   /* (game): once at the start of every frame, reads the controllers */
#define FN_PAD_READ      0x00421CA0u   /* (game): what is left of it without a debugging feature */
#define FN_POLL_DEVICES  0x00412AD0u   /* (which, or -1): reads the input devices into their buffers */
#define FN_POLL_BUTTON   0x00412BB0u   /* (button): counts for how long one of them has been down */
#define FN_DEBUG_LOG     0x00431430u   /* an empty function that 136 places still call with text */
#define FN_PLAY_FILM     0x00434AD5u   /* (path): plays one film through winplay.dll and returns */
#define GAME             0x004697A4u   /* -> the game's main record: +0x8A58 race clock, +0x90A0 which level */
#define FIRST_RACER      0x0046F550u   /* +8 its model, +0x40 forward, +0x58 speed, +0xC4 place on the course,
                                          +0xC8 laps done, +0xDC race clock at the start of the lap */
#define COURSE_LENGTH    0x0046DF20u
#define DEVICE_COUNT     0x0047681Cu
#define DEVICE_LIST      0x00476298u   /* 88 bytes each: +8 name, +48 buttons, +52 their list, +56 and +60 the buffer */
#define SOUND_LOCK       0x00476D88u   /* a CRITICAL_SECTION the game only creates once DirectSound opens */
#define DISC_FOLDER      "\\Setup\\WDWRacing\\"

static native32_module_t modules[] = { { EXE_NAME, EXE_BASE } };
static char game_dir[MAX_PATH], work_dir[MAX_PATH];
static char disc_letter;
static DWORD started, watchdog_s;
static HANDLE main_thread;

static struct { DWORD at; WORD vk; WORD ms; } keys[64];
static int key_count;

recomp_func_t recomp_lookup_manual(uint32_t va) { (void)va; return NULL; }

static void say(const char *kind, const char *fmt, ...) {
    char text[1024];
    va_list list;
    va_start(list, fmt);
    _vsnprintf(text, sizeof text - 1, fmt, list);
    va_end(list);
    text[sizeof text - 1] = 0;
    size_t n = strlen(text);
    while (n && (text[n - 1] == '\n' || text[n - 1] == '\r')) text[--n] = 0;
    fprintf(stderr, "%8lu %-7s %s\n", GetTickCount() - started, kind, text);
}

/* The game's functions call each other as plain C functions, which native32_replace does not see. So the
 * translated function itself is pointed at its stand-in as well. With --original the program's own machine
 * code runs, and the toolkit puts a trap at the function's address instead. */
static int original;
static uint32_t answered[16];
static int answer_count;

static void answer(uint32_t va, recomp_func_t stand_in) {
    native32_replace(va, stand_in);
    if (original) {
        if (answer_count < 16) answered[answer_count++] = va;
        return;
    }
    for (uint32_t i = 0; i < recomp_dispatch_count; i++) {
        if (recomp_dispatch_table[i].address != va) continue;
        uint8_t *at = (uint8_t *)(uintptr_t)recomp_dispatch_table[i].func;
        int32_t dist = (int32_t)((uint8_t *)(uintptr_t)stand_in - (at + 5));
        DWORD old;
        if (!VirtualProtect(at, 5, PAGE_EXECUTE_READWRITE, &old)) break;
        at[0] = 0xE9;                               /* jmp stand_in */
        memcpy(at + 1, &dist, 4);
        VirtualProtect(at, 5, old, &old);
        FlushInstructionCache(GetCurrentProcess(), at, 5);
        return;
    }
    fprintf(stderr, "cannot stand in for %08X\n", va);
}

/* ---- what the program asks of the machine --------------------------------------------------------- */

/* The game's own messages. Its format strings and arguments are on the guest's stack. Some come with
 * every frame: after three times such a line is left out, unless --chatty asks for all. */
static int chatty;
static void game_debug_log(void) {
    static struct { uint32_t format; unsigned seen; } lines[256];
    char text[1024];
    if (!chatty)
        for (int i = 0; i < 256; i++) {
            if (lines[i].format && lines[i].format != ARG(0)) continue;
            lines[i].format = ARG(0);
            if (lines[i].seen++ < (strchr(TEXT_AT(ARG(0)), '%') ? 40u : 3u)) break;
            g_esp += 4;
            return;
        }
    _vsnprintf(text, sizeof text - 1, TEXT_AT(ARG(0)), (va_list)(uintptr_t)(g_esp + 8));
    text[sizeof text - 1] = 0;
    say("game", "%s", text);
    g_esp += 4;
}

/* --no-films */
static void game_play_film(void) {
    say("film", "%s: left out", ARG(0) ? TEXT_AT(ARG(0)) : "");
    g_eax = 0;
    g_esp += 4;
}

/* ---- one frame at a time, for scripts and comparisons ------------------------------------------------
 *
 * --agent reads commands from standard input and answers each with one line of JSON. The game stands
 * still at the start of a frame until the next command. Keys are DirectInput codes (28 is Enter).
 *
 *   state                 where the game is
 *   step FRAMES [KEY ...] run that many frames with these keys held down
 *   shot                  write the last finished picture to frame.ppm in the work folder
 *   peek ADDRESS WORDS    1 to 256 words of the game's memory, address in hex
 *   quit
 *
 * The game waits for a 30th of a second to pass by asking for the time over and over. Here every
 * question moves a clock of its own by a millisecond, so a run takes as long as the machine needs and
 * is the same every time. */
static int agent;
static unsigned frames, frames_left;
static DWORD own_clock = 100000;
static uint8_t held[256];
static IDirectDrawSurface7 *front;

static DWORD WINAPI host_GetTickCount(void) { return ++own_clock; }

static void WINAPI host_GetSystemTime(SYSTEMTIME *t) {
    static const SYSTEMTIME fixed = { 2000, 11, 5, 10, 12, 0, 0, 0 };
    *t = fixed;
}

/* Speech and effects end when the sound card has played them, in real time, and the game waits for some
 * of them. So nothing is played in a scripted run, and nothing is ever still playing. Loading goes on
 * as usual: without a sound device the program does not get past its first sound bank. */
static const uint32_t sound_calls[] = {
    0x004146B0u, 0x004148B0u,                       /* play an effect */
    0x00415090u, 0x00415A70u,                       /* play speech or music */
    0x00414610u, 0x00415F80u,                       /* is it still playing? */
};
static void game_no_sound(void) { g_eax = 0; g_esp += 4; }

static void on_present(void *surface, int version) {
    if (version == 7) front = (IDirectDrawSurface7 *)surface;
}

static int save_picture(void) {
    char path[MAX_PATH];
    DDSURFACEDESC2 d = { 0 };
    d.dwSize = sizeof d;
    if (!front || FAILED(front->lpVtbl->Lock(front, NULL, &d, DDLOCK_READONLY | DDLOCK_WAIT, NULL))) return 0;
    _snprintf(path, sizeof path - 1, "%s\\frame.ppm", work_dir);
    path[sizeof path - 1] = 0;
    FILE *f = d.ddpfPixelFormat.dwRGBBitCount == 16 || d.ddpfPixelFormat.dwRGBBitCount == 32 ? fopen(path, "wb") : NULL;
    uint8_t *row = f ? malloc(3 * d.dwWidth) : NULL;
    if (row) {
        int green6 = d.ddpfPixelFormat.dwGBitMask == 0x7E0;
        fprintf(f, "P6\n%lu %lu\n255\n", d.dwWidth, d.dwHeight);
        for (DWORD y = 0; y < d.dwHeight; y++) {
            const uint8_t *in = (const uint8_t *)d.lpSurface + y * d.lPitch;
            for (DWORD x = 0; x < d.dwWidth; x++) {
                if (d.ddpfPixelFormat.dwRGBBitCount == 32) {
                    row[3 * x] = in[4 * x + 2], row[3 * x + 1] = in[4 * x + 1], row[3 * x + 2] = in[4 * x];
                    continue;
                }
                unsigned p = in[2 * x] | in[2 * x + 1] << 8, r = green6 ? p >> 11 : p >> 10 & 31;
                unsigned g = green6 ? p >> 5 & 63 : (p >> 5 & 31) << 1, b = p & 31;
                row[3 * x] = (uint8_t)(r << 3 | r >> 2);
                row[3 * x + 1] = (uint8_t)(g << 2 | g >> 4);
                row[3 * x + 2] = (uint8_t)(b << 3 | b >> 2);
            }
            fwrite(row, 3, d.dwWidth, f);
        }
    }
    free(row);
    if (f) fclose(f);
    front->lpVtbl->Unlock(front, NULL);
    return row != NULL;
}

static int readable(uint32_t at, uint32_t size) {
    MEMORY_BASIC_INFORMATION m;
    while (size) {
        if (!VirtualQuery((void *)(uintptr_t)at, &m, sizeof m) || m.State != MEM_COMMIT ||
            (m.Protect & (PAGE_NOACCESS | PAGE_GUARD))) return 0;
        uint32_t rest = (uint32_t)(uintptr_t)m.BaseAddress + (uint32_t)m.RegionSize - at;
        if (rest >= size) return 1;
        at += rest, size -= rest;
    }
    return 1;
}

/* The same names and units as OpenMagicalRacingTour's observations of the Dreamcast version, so that
 * one script can compare the two. */
static void agent_report(void) {
    uint32_t game = MEM32(GAME), model = MEM32(FIRST_RACER + 8);
    int level = game ? (int16_t)MEM16(game + 0x90A0) : -1;
    printf("{\"frame\":%u,\"clock\":%lu,\"game\":", frames, own_clock);
    if (level < 0 || level > 12 || !readable(model, 0x60)) {
        printf("{\"active\":false,\"level\":%d}}\n", level);
        return;
    }
    uint32_t ticks = MEM32(game + 0x8A58), lap_from = MEM32(FIRST_RACER + 0xDC);
    printf("{\"active\":true,\"course\":%d,\"race_ticks\":%u,\"position\":[%d,%d,%d],\"forward_xy\":[%d,%d],"
           "\"speed_raw\":%d,\"laps_completed\":%d,\"lap_ticks\":%u,\"course_position\":%d,\"course_length\":%d}}\n",
           level, ticks, (int16_t)MEM16(model + 0x58), (int16_t)MEM16(model + 0x5A), (int16_t)MEM16(model + 0x5C),
           (int16_t)MEM16(FIRST_RACER + 0x40), (int16_t)MEM16(FIRST_RACER + 0x42), (int)MEM32(FIRST_RACER + 0x58),
           (int)MEM32(FIRST_RACER + 0xC8), ticks - lap_from, (int)MEM32(FIRST_RACER + 0xC4), (int)MEM32(COURSE_LENGTH));
}

/* The game's own function with one argument */
static uint32_t call1(uint32_t va, uint32_t argument) {
    uint32_t stack = g_esp;
    native32_call_guest(va, 1, &argument);
    g_esp = stack;
    return g_eax;
}

/* The scripted keys take the place of the real devices. */
static void agent_poll(void) {
    for (uint32_t i = 0, n = MEM32(DEVICE_COUNT); i < n; i++) {
        uint32_t device = DEVICE_LIST + 88 * i, room = MEM32(device + 56), at = MEM32(device + 60);
        int keyboard = !strncmp(TEXT_AT(device + 8), "keyboard", 8) && room == 256;
        for (uint32_t k = 0; k < room; k++) MEM8(at + k) = keyboard && held[k] ? 0x80 : 0;
        for (uint32_t b = 0; b < MEM32(device + 48); b++) call1(FN_POLL_BUTTON, MEM32(device + 52) + 52 * b);
    }
    g_eax = 1;
    g_esp += 4;
}

static void agent_turn(void) {
    char line[256];
    if (frames > 1 && !frames_left) agent_report();
    while (!frames_left) {
        if (!fgets(line, sizeof line, stdin) || !strncmp(line, "quit", 4)) TerminateProcess(GetCurrentProcess(), 0);
        if (!strncmp(line, "state", 5)) agent_report();
        else if (!strncmp(line, "shot", 4)) {
            if (save_picture()) agent_report();
            else puts("{\"error\":\"no picture yet\"}");
        } else if (!strncmp(line, "step ", 5)) {
            uint8_t now[256] = { 0 };
            char *p = line + 5;
            unsigned n = strtoul(p, &p, 10), good = n > 0 && n <= 7200;
            for (;;) {
                char *end;
                unsigned k = strtoul(p, &end, 10);
                if (end == p) break;
                p = end;
                if (!k || k > 255) good = 0;
                else now[k] = 1;
            }
            while (*p == ' ') p++;
            if (good && (*p == '\n' || *p == '\r')) { memcpy(held, now, sizeof held); frames_left = n; break; }
            puts("{\"error\":\"step wants 1 to 7200 frames, then key codes from 1 to 255\"}");
        } else if (!strncmp(line, "peek ", 5)) {
            char *p = line + 5;
            uint32_t at = strtoul(p, &p, 16);
            unsigned n = strtoul(p, NULL, 10);
            if (!n || n > 256 || !readable(at, 4 * n)) { puts("{\"error\":\"not readable\"}"); continue; }
            printf("{\"words\":[");
            for (unsigned i = 0; i < n; i++) printf(i ? ",%u" : "%u", MEM32(at + 4 * i));
            puts("]}");
        } else puts("{\"error\":\"use state, step FRAMES [KEY ...], shot, peek ADDRESS WORDS or quit\"}");
    }
    --frames_left;
}

static void game_pad_process(void) {
    uint32_t game = ARG(0);
    ++frames;
    if (agent) agent_turn();
    call1(FN_PAD_READ, game);
    g_esp += 4;
}

/* The original loop overflows on anything faster than about 200 MHz per millisecond counted. */
static void game_cpu_hz(void) {
    g_eax = 800000000u;
    g_esp += 4;
}

static BOOL WINAPI host_GetVersionExA(OSVERSIONINFOA *v) {
    if (v->dwOSVersionInfoSize < sizeof *v) { SetLastError(ERROR_INSUFFICIENT_BUFFER); return FALSE; }
    v->dwMajorVersion = 4;
    v->dwMinorVersion = 10;
    v->dwBuildNumber = 0x040A07CE;
    v->dwPlatformId = VER_PLATFORM_WIN32_WINDOWS;
    v->szCSDVersion[0] = 0;
    return TRUE;
}

/* The disc: one drive letter that is free on this machine stands for it, and what the game opens under
 * its folder there comes from the game folder. */
static int on_disc(const char *path) {
    return path && disc_letter && (path[0] | 32) == (disc_letter | 32) && path[1] == ':';
}

static const char *real_path(const char *path, char *room) {
    if (!on_disc(path)) return path;
    const char *rest = path + 2;
    size_t n = strlen(DISC_FOLDER);
    if (!_strnicmp(rest, DISC_FOLDER, n)) rest += n;
    else while (*rest == '\\' || *rest == '/') rest++;
    _snprintf(room, MAX_PATH - 1, "%s\\%s", game_dir, rest);
    room[MAX_PATH - 1] = 0;
    return room;
}

static UINT WINAPI host_GetDriveTypeA(LPCSTR root) {
    if (on_disc(root)) return DRIVE_CDROM;
    UINT type = GetDriveTypeA(root);
    return type == DRIVE_CDROM ? DRIVE_NO_ROOT_DIR : type;
}

static HANDLE WINAPI host_CreateFileA(LPCSTR name, DWORD access, DWORD share, SECURITY_ATTRIBUTES *sa,
                                      DWORD how, DWORD flags, HANDLE like) {
    char room[MAX_PATH];
    const char *path = real_path(name, room);
    HANDLE h = CreateFileA(path, access, share, sa, how, flags, like);
    DWORD error = GetLastError();
    say("file", "%s%s%s", name, path != name ? " (disc)" : "", h == INVALID_HANDLE_VALUE ? ": not found" : "");
    SetLastError(error);
    return h;
}

static DWORD WINAPI host_GetFileAttributesA(LPCSTR name) {
    char room[MAX_PATH];
    return GetFileAttributesA(real_path(name, room));
}

static HANDLE WINAPI host_FindFirstFileA(LPCSTR name, WIN32_FIND_DATAA *out) {
    char room[MAX_PATH];
    return FindFirstFileA(real_path(name, room), out);
}

static void shim_MessageBoxA(void) {
    UINT type = ARG(3);
    say("box", "%s | %s", ARG(2) ? TEXT_AT(ARG(2)) : "", ARG(1) ? TEXT_AT(ARG(1)) : "");
    switch (type & MB_TYPEMASK) {
    case MB_YESNO: case MB_YESNOCANCEL: g_eax = IDYES; break;
    case MB_RETRYCANCEL: g_eax = IDCANCEL; break;
    default: g_eax = IDOK; break;
    }
    g_esp += 4 + 16;
}

/* ---- the installer's registry key ------------------------------------------------------------------ */

static int write_registry(void) {
    char path[MAX_PATH], *p;
    _snprintf(path, sizeof path - 1, "%s\\wdwracing-recomp.reg", work_dir);
    path[sizeof path - 1] = 0;
    if (GetFileAttributesA(path) == INVALID_FILE_ATTRIBUTES) {
        char dir[2 * MAX_PATH] = "";
        FILE *f = fopen(path, "w");
        if (!f) return 0;
        for (p = game_dir; *p; p++) { char c[3] = { *p, *p == '\\' ? '\\' : 0, 0 }; strcat(dir, c); }
        fprintf(f, "REGEDIT4\n\n[HKEY_LOCAL_MACHINE\\Software\\Disney Interactive\\"
                   "Walt Disney World Quest Magical Racing Tour]\n\"InstallDir\"=\"%s\"\n", dir);
        fclose(f);
    }
    return native32_registry(path);
}

/* ---- keeping an eye on it ---------------------------------------------------------------------------- */

static LONG CALLBACK crash(EXCEPTION_POINTERS *ep) {
    DWORD code = ep->ExceptionRecord->ExceptionCode;
    if (code != EXCEPTION_ACCESS_VIOLATION && code != EXCEPTION_ILLEGAL_INSTRUCTION &&
        code != EXCEPTION_INT_DIVIDE_BY_ZERO && code != EXCEPTION_PRIV_INSTRUCTION &&
        code != EXCEPTION_STACK_OVERFLOW) return EXCEPTION_CONTINUE_SEARCH;
    say("crash", "%08lX at %08lX, address %08lX", code, ep->ContextRecord->Eip,
        ep->ExceptionRecord->NumberParameters > 1 ? (DWORD)ep->ExceptionRecord->ExceptionInformation[1] : 0);
    fprintf(stderr, "  in sub_%08X, last native call %s\n", g_cur_func, g_cur_import ? g_cur_import : "none");
    fprintf(stderr, "  eax=%08X ecx=%08X edx=%08X ebx=%08X esp=%08X ebp=%08X esi=%08X edi=%08X\n",
            g_eax, g_ecx, g_edx, g_ebx, g_esp, g_ebp, g_esi, g_edi);
    native32_dump_icalls(12);
    recomp_trace_flush();
    TerminateProcess(GetCurrentProcess(), 3);
    return EXCEPTION_CONTINUE_SEARCH;
}

static DWORD WINAPI watchdog(LPVOID unused) {
    (void)unused;
    Sleep(watchdog_s * 1000);
    CONTEXT c = { 0 };
    c.ContextFlags = CONTEXT_CONTROL;
    if (main_thread && SuspendThread(main_thread) != (DWORD)-1) {
        GetThreadContext(main_thread, &c);
        ResumeThread(main_thread);
    }
    say("stop", "%lu s are up: in sub_%08X, last native call %s, host eip %08lX", watchdog_s, g_cur_func,
        g_cur_import ? g_cur_import : "none", c.Eip);
    native32_dump_icalls(8);
    recomp_trace_flush();
    TerminateProcess(GetCurrentProcess(), 4);
    return 0;
}

static void send_key(WORD vk, int up) {
    INPUT in = { 0 };
    in.type = INPUT_KEYBOARD;
    in.ki.wVk = vk;
    in.ki.wScan = (WORD)MapVirtualKeyA(vk, 0);
    in.ki.dwFlags = (up ? KEYEVENTF_KEYUP : 0) | (vk >= VK_PRIOR && vk <= VK_DELETE ? KEYEVENTF_EXTENDEDKEY : 0);
    SendInput(1, &in, sizeof in);
}

/* --key: presses may overlap, so that one can steer while another holds the accelerator. */
static DWORD WINAPI key_player(LPVOID unused) {
    static char state[64];
    int left = 2 * key_count;
    (void)unused;
    while (left) {
        DWORD now = GetTickCount() - started;
        for (int i = 0; i < key_count; i++) {
            if (!state[i] && now >= keys[i].at) {
                say("key", "%02X for %u ms", keys[i].vk, keys[i].ms);
                send_key(keys[i].vk, 0);
                state[i] = 1, left--;
            } else if (state[i] == 1 && now >= keys[i].at + keys[i].ms) {
                send_key(keys[i].vk, 1);
                state[i] = 2, left--;
            }
        }
        Sleep(5);
    }
    return 0;
}

/* ---- start ------------------------------------------------------------------------------------------- */

static int usage(void) {
    printf("usage: wdwracing --run [--game DIR] [--work DIR] [--watchdog SECONDS] [--key VK@SECONDS[:MS]]\n"
           "                 [--agent] [--original] [--no-films] [--chatty] [--log FILE] [--native-trace]\n"
           "  --game   the folder with WDWRacing.exe from your own UK disc (default: game)\n"
           "  --work   where the game's settings are kept (default: beside the game)\n"
           "  --original  run the program's own machine code on this host, to compare with\n");
    recomp_trace_help();
    return 1;
}

static int host_main(int argc, char **argv) {
    const char *game = "game", *work = NULL;
    char exe[MAX_PATH], line[MAX_PATH + 16];
    int run = 0, no_films = 0;
    setvbuf(stderr, NULL, _IONBF, 0);
    setvbuf(stdout, NULL, _IONBF, 0);
    for (int i = 1; i < argc; i++) {
        int n = recomp_trace_arg(argc, argv, i);
        if (n) { i += n - 1; continue; }
        if (!strcmp(argv[i], "--run")) run = 1;
        else if (!strcmp(argv[i], "--game") && i + 1 < argc) game = argv[++i];
        else if (!strcmp(argv[i], "--work") && i + 1 < argc) work = argv[++i];
        else if (!strcmp(argv[i], "--watchdog") && i + 1 < argc) watchdog_s = strtoul(argv[++i], NULL, 0);
        else if (!strcmp(argv[i], "--no-films")) no_films = 1;
        else if (!strcmp(argv[i], "--agent")) agent = no_films = 1;
        else if (!strcmp(argv[i], "--chatty")) chatty = 1;
        else if (!strcmp(argv[i], "--original")) original = 1;
        else if (!strcmp(argv[i], "--native-trace")) native32_trace_native = 1;
        else if (!strcmp(argv[i], "--log") && i + 1 < argc) {
            if (!freopen(argv[++i], "a", stderr)) return 1;
            setvbuf(stderr, NULL, _IONBF, 0);
        }
        else if (!strcmp(argv[i], "--key") && i + 1 < argc && strchr(argv[i + 1], '@') && key_count < 64) {
            char *at = strchr(argv[++i], '@') + 1, *ms = strchr(at, ':');
            keys[key_count].vk = (WORD)strtoul(argv[i], NULL, 0);
            keys[key_count].at = (DWORD)(atof(at) * 1000);
            keys[key_count++].ms = ms ? (WORD)min(atoi(ms + 1), 65535) : 120;
        } else return usage();
    }
    GetFullPathNameA(game, MAX_PATH, game_dir, NULL);
    GetFullPathNameA(work ? work : game, MAX_PATH, work_dir, NULL);
    _snprintf(exe, sizeof exe - 1, "%s\\" EXE_NAME, game_dir);
    exe[sizeof exe - 1] = 0;
    native32_hold_image(exe, EXE_BASE);
    native32_init();
    for (char c = 'Z'; c >= 'D' && !disc_letter; c--) {
        char root[4] = { c, ':', '\\', 0 };
        if (GetDriveTypeA(root) == DRIVE_NO_ROOT_DIR) disc_letter = c;
    }
    native32_redirect("GetVersionExA", (void *)host_GetVersionExA);
    native32_redirect("GetDriveTypeA", (void *)host_GetDriveTypeA);
    native32_redirect("CreateFileA", (void *)host_CreateFileA);
    native32_redirect("GetFileAttributesA", (void *)host_GetFileAttributesA);
    native32_redirect("FindFirstFileA", (void *)host_FindFirstFileA);
    native32_on_present(on_present);
    if (agent) {
        native32_redirect("GetTickCount", (void *)host_GetTickCount);
        native32_redirect("GetSystemTime", (void *)host_GetSystemTime);
        native32_redirect("GetLocalTime", (void *)host_GetSystemTime);
    }
    if (!write_registry()) { fprintf(stderr, "cannot write the settings file in %s\n", work_dir); return 1; }
    _snprintf(line, sizeof line - 1, "\"%s\"", exe);
    line[sizeof line - 1] = 0;
    native32_set_command_line(line);
    AddVectoredExceptionHandler(0, crash);
    SetDllDirectoryA(game_dir);
    if (native32_modules_map(game_dir, game_dir, modules, 1) != 1) {
        fprintf(stderr, "cannot map %s at 0x%08X\n", exe, EXE_BASE);
        return 1;
    }
    native32_shim_t shims[] = { { "MessageBoxA", shim_MessageBoxA } };
    int missing = native32_modules_bind(shims, 1);
    if (missing) fprintf(stderr, "warning: %d imports unresolved\n", missing);
    if (original && !native32_set_native(EXE_BASE)) return 1;
    if (!original || !agent) answer(FN_DEBUG_LOG, game_debug_log);
    answer(FN_CPU_HZ, game_cpu_hz);
    answer(FN_PAD_PROCESS, game_pad_process);
    if (no_films) answer(FN_PLAY_FILM, game_play_film);
    if (agent) {
        answer(FN_POLL_DEVICES, agent_poll);
        for (int i = 0; i < (int)(sizeof sound_calls / sizeof *sound_calls); i++) answer(sound_calls[i], game_no_sound);
    }
    if (original && native32_lift_in_native(answered, answer_count) != answer_count) return 1;
    InitializeCriticalSection((CRITICAL_SECTION *)(uintptr_t)SOUND_LOCK);
    IMAGE_NT_HEADERS32 *nt = (IMAGE_NT_HEADERS32 *)(uintptr_t)(EXE_BASE + MEM32(EXE_BASE + 0x3C));
    uint32_t entry = EXE_BASE + nt->OptionalHeader.AddressOfEntryPoint;
    if (!agent) printf("%u translated functions, disc on %c:\n", recomp_dispatch_count, disc_letter ? disc_letter : '-');
    if (!run) { printf("mapped and bound; --run enters %08X\n", entry); return missing ? 1 : 0; }
    if (!SetCurrentDirectoryA(game_dir)) return 1;
    started = GetTickCount();
    DuplicateHandle(GetCurrentProcess(), GetCurrentThread(), GetCurrentProcess(), &main_thread, 0, FALSE,
                    DUPLICATE_SAME_ACCESS);
    if (watchdog_s) CloseHandle(CreateThread(NULL, 0, watchdog, NULL, 0, NULL));
    if (key_count) CloseHandle(CreateThread(NULL, 0, key_player, NULL, 0, NULL));
    if (!native32_attach_imports(EXE_BASE)) return 1;
    native32_call_guest(entry, 0, NULL);
    say("end", "the program returned %u", g_eax);
    return (int)g_eax;
}

/* Translated code nests deeply on the host's stack: 16 MB on a thread of its own. The first thread is
 * linked with a small one so that it fits below the image. */
static int arg_count;
static char **arg_list;
static DWORD WINAPI host_thread(LPVOID unused) { (void)unused; return (DWORD)host_main(arg_count, arg_list); }

int main(int argc, char **argv) {
    DWORD code = 1;
    arg_count = argc;
    arg_list = argv;
    HANDLE t = CreateThread(NULL, 16u << 20, host_thread, NULL, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL);
    if (!t) return 1;
    WaitForSingleObject(t, INFINITE);
    GetExitCodeThread(t, &code);
    return (int)code;
}

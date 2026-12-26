/* WDWRacing UK, local compatibility lab for sp00nznet/pcrecomp.
 * Uses native32's public host interface and the high image base used by
 * sp00nznet/hellbender (MIT, see LICENSE-MIT). No retail data or lifted C here.
 * The program never calls the game's startup routine, graphics or sound.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "native32.h"

enum { IMAGE_BASE_UK = 0x400000, UK_ENTRIES = 2566 };
static uint32_t scratch[0x10000 / 4];
static unsigned checked, failed, calls;
static const char *input_path;

recomp_func_t recomp_lookup_manual(uint32_t va) {
    (void)va;
    return NULL;
}

static void expect(const char *field, uint32_t got, uint32_t want) {
    ++checked;
    if (got != want) {
        ++failed;
        fprintf(stderr, "%s mismatch at call %u\n", field, calls);
    }
}

/* The selected functions are cdecl. Preserve the caller's stack between cases. */
static uint32_t call(uint32_t address, uint32_t n, uint32_t a, uint32_t b) {
    uint32_t args[2] = {a, b};
    mach_enter();
    uint32_t initial = g_esp;
    native32_call_guest(address, (int)n, args);
    uint32_t result = g_eax;
    ++calls;
    expect("stack", g_esp + 4 * n, initial);
    g_esp = initial;
    mach_leave();
    return result;
}

static void one_round(unsigned i, uint32_t v) {
    const uint32_t p = (uint32_t)(uintptr_t)scratch;
    const uint32_t signal = p + 0xa000;
    const uint32_t view = i % 2, page = (i / 2) % 2;
    const uint32_t size = 64 + 32 * i;
    const uint32_t flag = 0x2000000;
    memset(scratch, 0, sizeof scratch);
    MEM32(0x4697a4) = p;
    MEM32(0x4805a0) = 2;
    for (uint32_t n = 1; n <= 4; ++n) MEM32(0x4767a4 + 0x150 * n) = n & 1;
    expect("camera", call(0x407900, 1, v, 0), v ? 0x48d0a0u : 0x48ce80u);
    expect("voice", call(0x415f80, 1, v, 0), v == 1 || v == 3);
    MEM32(p + 0x8a60) = v ^ 0x8a60;
    MEM32(p + 0x8a88) = v ^ 0x8a88;
    call(0x421cc0, 0, 0, 0);
    expect("pad one", MEM32(p + 0x8a60), 0);
    expect("pad two", MEM32(p + 0x8a88), 0);
    MEM32(p + 0x8a4c) = page;
    MEM32(p + 0x28) = size;
    MEM32(p + 0x3c) = p + 0x1000;
    call(0x4268b0, 1, view, 0);
    expect("view", MEM32(0x4805a4), view);
    expect("ordering table", MEM32(p + 0x38), p + 0x1400 + 8 * (size + 128) * (2 * page + view));
    call(0x426bb0, 1, p, 0);
    expect("flipped page", MEM32(p + 0x8a4c), 1 - page);
    MEM32(p + 4) = signal;
    MEM32(signal) = v;
    call(0x42c240, 1, p, 0);
    expect("red", MEM32(0x481400), (v & 254) * 8);
    expect("green", MEM32(0x481d78), ((v >> 8) & 254) * 8);
    expect("blue", MEM32(0x481d6c), ((v >> 16) & 254) * 8);
    expect("ambient", MEM32(0x48b930), v);
    MEM32(signal + 4) = signal + 0x100;
    MEM32(signal + 0x120) = i ? signal + 0x200 : 0;
    MEM32(signal + 0x210) = v;
    expect("start", call(0x447600, 2, p, signal), 2);
    expect("running", MEM32(signal + 0x210), i ? v | flag : v);
    expect("stop", call(0x447620, 2, p, signal), 2);
    expect("stopped", MEM32(signal + 0x210), i ? v & ~flag : v);
    MEM32(signal + 4) = v;
    MEM32(p + 0x2c) = i % 4;
    MEM32(p + 0x60) = signal + 0x400;
    MEM32(signal + 0x500) = 256;
    int32_t limit = (int32_t)v >> (i % 4);
    expect("size", call(0x4477c0, 2, p, signal), 2);
    expect("limit", MEM32(p + 0x28), limit > 256 ? 256 : (uint32_t)limit);
    expect("count", call(0x4478f0, 2, p, signal), (int32_t)v > 0 ? 2 : 0);
    expect("counter", MEM32(signal + 4), (int32_t)v > 0 ? v - 1 : v);
    MEM32(signal + 4) = signal + 0x100;
    MEM32(signal + 0x118) = v;
    expect("resurrect", call(0x4479b0, 2, p, signal), 2);
    expect("visible", MEM32(signal + 0x118), v & ~16u);
    expect("hide", call(0x447b30, 2, p, signal), 1);
    expect("background off", MEM32(p + 0x9060), 1);
    expect("show", call(0x447b50, 2, p, signal), 1);
    expect("background on", MEM32(p + 0x9060), 0);
    MEM32(signal + 4) = v;
    expect("sky", call(0x448580, 2, p, signal), 2);
    expect("sky angle", MEM32(p + 0x9088), v);
    expect("ground", call(0x4485a0, 2, p, signal), 2);
    expect("ground angle", MEM32(p + 0x908c), v);
}

static DWORD WINAPI verify(LPVOID unused) {
    (void)unused;
    static const uint32_t values[] = {0,1,2,3,4,5,0xffff,0xffffffff,0x7fffffff,0x80000000,0x31743bc1,0xa8760d32};
    if (recomp_dispatch_count != UK_ENTRIES) {
        fprintf(stderr, "unexpected function count\n");
        return 2;
    }
    native32_hold_image(input_path, IMAGE_BASE_UK);
    native32_init();
    if (native32_map(input_path, IMAGE_BASE_UK) < 0x90000) {
        fprintf(stderr, "cannot map the UK image\n");
        return 2;
    }
    for (unsigned i = 0; i < sizeof values / sizeof values[0]; ++i) one_round(i, values[i]);
    printf("WDW native32 entries=%u calls=%u checks=%u failed=%u\n",
           recomp_dispatch_count, calls, checked, failed);
    return failed || calls != 180 || checked != 528;
}

int main(int argc, char **argv) {
    if (argc != 3 || strcmp(argv[1], "--verify-uk")) {
        fprintf(stderr, "Use tools/native_lab.py with your own UK disc files.\n");
        return 2;
    }
    input_path = argv[2];
    DWORD result = 2;
    HANDLE thread = CreateThread(NULL, 16u << 20, verify, NULL, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL);
    if (!thread) return 2;
    if (WaitForSingleObject(thread, 60000) == WAIT_OBJECT_0) GetExitCodeThread(thread, &result);
    CloseHandle(thread);
    return (int)result;
}

/* pcrecomp's native32 host is guarded for MSVC because of its inline assembly. Clang takes the
 * same syntax for a mingw-w64 target, so satisfy the guard once the headers are in. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <dbghelp.h>
#include <tlhelp32.h>
#include <winternl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <float.h>
#include <math.h>
#include <locale.h>
#define __INTRIN_H   /* Clang's own: clashes with the mingw-w64 headers above */
#define _MSC_VER 1930
#define _M_IX86 600
#include <cpuid.h>
#ifndef HAVE_CPUIDEX
static __inline__ void __cpuidex(int r[4], int leaf, int sub) { __cpuid_count(leaf, sub, r[0], r[1], r[2], r[3]); }
#endif
#include "native32.c"

// SPDX-License-Identifier: GPL-2.0-only
/*
 * Kbuild cannot link mpam.ko from an object that is itself named mpam.o,
 * so the plain Kbuild build compiles mpam.c through this file. Kleaf
 * builds from modules.bzl and does not use it.
 */
#include "mpam.c"

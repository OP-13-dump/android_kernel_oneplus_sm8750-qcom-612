# SPDX-License-Identifier: GPL-2.0
#
# Build soc-repo as one external module tree with plain Kbuild:
#   make -C common O=<out> KCONFIG_EXT_PREFIX=../soc-repo/ M=../soc-repo modules
# The kernel must be configured with the same KCONFIG_EXT_PREFIX so its
# .config carries the soc-repo options (see Kconfig.ext).

# Kleaf builds these drivers with soc-repo's headers ahead of common's
# (ddk_headers linux_includes), and some soc-repo headers replace common
# ones. NOSTDINC_FLAGS comes before LINUXINCLUDE on every compile and is
# exported, so the order carries into every subdirectory.
NOSTDINC_FLAGS += \
	-I$(src)/arch/arm64/include \
	-I$(src)/arch/arm64/include/uapi \
	-I$(src)/include \
	-I$(src)/include/uapi

# Some modules build from ACK sources that Kleaf copies in from common
# (common_sources.bzl); put them in place before descending. The script
# also prints the header directories Kleaf adds per module (headers in a
# module's srcs outside its own directory, and its includes).
soc-prepare := $(shell python3 $(src)/kleaf-scripts/prepare_inline.py $(src) $(srctree) 2>&1 || echo FAILED)
ifneq ($(filter FAILED Traceback,$(soc-prepare)),)
$(error kleaf-scripts/prepare_inline.py: $(soc-prepare))
endif

# Those directories, then both tree roots for private headers such as
# "kernel/sched/sched.h" (a soc-repo copy wins). They must come after the
# kernel's own include/ so <crypto/hash.h> is not taken from common/crypto/;
# subdir-ccflags-y follows LINUXINCLUDE and is inherited by subdirectories.
subdir-ccflags-y += $(addprefix -I$(src)/,$(soc-prepare)) -I$(src) -I$(srctree) \
	-I$(srctree)/../sm8750-modules/oplus/kernel/oplus_kernel_headers/include

soc-oplus-symvers := \
	$(srctree)/../sm8750-modules/oplus/kernel/boot/Module.symvers \
	$(srctree)/../sm8750-modules/oplus/kernel/storage/storage_feature_in_module/common/ufs_oplus_dbg/Module.symvers

KBUILD_EXTRA_SYMBOLS += $(wildcard $(soc-oplus-symvers))
ifneq ($(words $(wildcard $(soc-oplus-symvers))),2)
export KBUILD_MODPOST_WARN := 1
endif

obj-y += arch/arm64/gunyah/
obj-y += drivers/
obj-y += kernel/
obj-y += lib/
obj-y += net/
obj-y += sound/

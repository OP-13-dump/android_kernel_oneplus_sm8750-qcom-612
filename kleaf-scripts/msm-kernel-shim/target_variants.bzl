# SPDX-License-Identifier: GPL-2.0-only
# Re-export the soc-repo target/variant helpers under //msm-kernel.

load(
    "//soc-repo:target_variants.bzl",
    _get_all_la_variants = "get_all_la_variants",
    _get_all_le_variants = "get_all_le_variants",
    _get_all_non_la_variants = "get_all_non_la_variants",
    _get_all_variants = "get_all_variants",
    _get_all_vm_variants = "get_all_vm_variants",
    _la_variants = "la_variants",
    _targets = "targets",
)

targets = _targets
la_variants = _la_variants
get_all_la_variants = _get_all_la_variants
get_all_le_variants = _get_all_le_variants
get_all_vm_variants = _get_all_vm_variants
get_all_non_la_variants = _get_all_non_la_variants
get_all_variants = _get_all_variants

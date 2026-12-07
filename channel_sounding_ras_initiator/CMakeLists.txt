#
# Copyright (c) 2024 Nordic Semiconductor
#
# SPDX-License-Identifier: LicenseRef-Nordic-5-Clause
#

cmake_minimum_required(VERSION 3.20.0)

# Workaround for Seeed XIAO nRF54L15 OpenOCD RRAM write-buffer bug in NCS v3.4.0:
# openocd.cfg's nrf54l-load enables RRAMC 16-byte write buffering (0x5004b500 = 0x101)
# without triggering TASKS_COMMITWRITEBUF (0x5004b008 = 1) before reset, which drops
# the trailing <16 bytes of .data in RRAM and causes a boot-time BusFault.
macro(app_set_runner_args)
  if(CONFIG_SOC_NRF54L15_CPUAPP AND NOT _xiao_rram_commit_added)
    set(_xiao_rram_commit_added TRUE)
    board_runner_args(openocd
      "--cmd-post-verify=mww 0x5004b008 1"
      "--cmd-post-verify=sleep 10"
      "--cmd-post-verify=mww 0x5004b500 0"
    )
  endif()
endmacro()

find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(NONE)

FILE(GLOB app_sources src/*.c)
# NORDIC SDK APP START
target_sources(app PRIVATE
	${app_sources}
)
# NORDIC SDK APP END

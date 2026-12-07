cmake_minimum_required(VERSION 3.20.0)

# Commit nRF54L15 RRAM 16-byte write buffer before OpenOCD resets the target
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

project(my_xiao_app)

target_sources(app PRIVATE src/main.c)

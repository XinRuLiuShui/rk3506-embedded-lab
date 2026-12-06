# 交叉编译 hello 示例
# 工具链来自 SDK 的 prebuilts 目录
CROSS_COMPILE ?= /home/cien/projects/embedded/rk3506/sdk/rk3506_linux6.1_sdk_v1.2.0_evb/prebuilts/gcc/linux-x86/arm/gcc-arm-10.3-2021.07-x86_64-arm-none-linux-gnueabihf/bin/arm-none-linux-gnueabihf-
CC := $(CROSS_COMPILE)gcc
CFLAGS ?= -O2 -Wall -Wextra
TARGET := hello

all: $(TARGET)

$(TARGET): hello.c
	$(CC) $(CFLAGS) -o $@ $<

clean:
	rm -f $(TARGET)

.PHONY: all clean

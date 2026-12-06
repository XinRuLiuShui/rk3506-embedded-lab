// SPDX-License-Identifier: GPL-2.0
/*
 * mychar_test.c —— 用户态测试 /dev/mychar
 *
 * 对应驱动里的 file_operations：
 *   open  -> write -> read -> ioctl -> close
 */

#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

#define DEV_NAME "/dev/mychar"

#define MYCHAR_IOC_MAGIC	'k'
#define MYCHAR_IOC_GET_SIZE	_IOR(MYCHAR_IOC_MAGIC, 1, int)
#define MYCHAR_IOC_GET_OPENS	_IOR(MYCHAR_IOC_MAGIC, 2, int)
#define MYCHAR_IOC_CLEAR	_IO(MYCHAR_IOC_MAGIC, 3)

int main(void)
{
	const char *msg = "hello from userspace";
	char buf[512] = { 0 };
	int fd, size = 0, opens = 0;
	ssize_t n;

	fd = open(DEV_NAME, O_RDWR);
	if (fd < 0) {
		perror("open " DEV_NAME);
		return 1;
	}

	n = write(fd, msg, strlen(msg));
	if (n < 0) {
		perror("write");
		close(fd);
		return 1;
	}
	printf("wrote %zd bytes\n", n);

	n = read(fd, buf, sizeof(buf) - 1);
	if (n < 0) {
		perror("read");
		close(fd);
		return 1;
	}
	printf("read back (%zd): %s\n", n, buf);

	if (ioctl(fd, MYCHAR_IOC_GET_SIZE, &size) < 0) {
		perror("ioctl GET_SIZE");
		close(fd);
		return 1;
	}
	printf("buffer size: %d\n", size);

	if (ioctl(fd, MYCHAR_IOC_GET_OPENS, &opens) < 0) {
		perror("ioctl GET_OPENS");
		close(fd);
		return 1;
	}
	printf("open count: %d\n", opens);

	if (ioctl(fd, MYCHAR_IOC_CLEAR) < 0) {
		perror("ioctl CLEAR");
		close(fd);
		return 1;
	}
	printf("cleared\n");

	close(fd);
	return 0;
}

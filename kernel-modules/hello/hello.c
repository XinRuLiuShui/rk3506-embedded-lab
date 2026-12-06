// SPDX-License-Identifier: GPL-2.0
/*
 * hello.c —— RK3506 内核模块练习
 *
 * 功能：
 *   1. 加载/卸载时打印日志
 *   2. 模块参数 count：加载时打印 count 次
 *   3. /proc/hello：用户空间读取模块状态
 *
 * 加载：
 *   insmod hello.ko count=5
 *   dmesg | tail
 *   cat /proc/hello
 *
 * 卸载：
 *   rmmod hello
 */

#include <linux/init.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/moduleparam.h>
#include <linux/proc_fs.h>
#include <linux/seq_file.h>

static int count = 1;
module_param(count, int, 0644);
MODULE_PARM_DESC(count, "Number of hello messages printed at load time (1-20)");

static struct proc_dir_entry *hello_proc;

static int hello_show(struct seq_file *m, void *v)
{
	seq_printf(m, "hello: count=%d\n", count);
	seq_printf(m, "driver: rk3506 hello_module\n");
	return 0;
}

static int hello_open(struct inode *inode, struct file *file)
{
	return single_open(file, hello_show, NULL);
}

static const struct proc_ops hello_proc_ops = {
	.proc_open	= hello_open,
	.proc_read	= seq_read,
	.proc_lseek	= seq_lseek,
	.proc_release	= single_release,
};

static int __init hello_init(void)
{
	int i;

	if (count < 1)
		count = 1;
	if (count > 20)
		count = 20;

	for (i = 1; i <= count; i++)
		pr_info("hello: loaded (%d/%d)\n", i, count);

	hello_proc = proc_create("hello", 0444, NULL, &hello_proc_ops);
	if (!hello_proc) {
		pr_err("hello: failed to create /proc/hello\n");
		return -ENOMEM;
	}

	return 0;
}

static void __exit hello_exit(void)
{
	remove_proc_entry("hello", NULL);
	pr_info("hello: unloaded\n");
}

module_init(hello_init);
module_exit(hello_exit);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("XinRuLiuShui");
MODULE_DESCRIPTION("RK3506 hello kernel module with module_param and /proc");
MODULE_VERSION("0.2");

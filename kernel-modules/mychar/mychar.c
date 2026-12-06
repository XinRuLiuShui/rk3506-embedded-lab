// SPDX-License-Identifier: GPL-2.0
/*
 * mychar.c —— RK3506 字符设备驱动练习
 *
 * 演示：
 *   - alloc_chrdev_region / cdev_init / cdev_add
 *   - file_operations: open / release / read / write / unlocked_ioctl
 *   - copy_to_user / copy_from_user
 *   - class_create + device_create 自动生成 /dev/mychar
 *   - mutex 保护共享缓冲区
 *
 * 加载后：
 *   ls -l /dev/mychar
 *   echo "hello" > /dev/mychar
 *   cat /dev/mychar
 *   /tmp/mychar_test
 *   rmmod mychar
 */

#include <linux/atomic.h>
#include <linux/cdev.h>
#include <linux/device.h>
#include <linux/fs.h>
#include <linux/init.h>
#include <linux/ioctl.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/sched.h>
#include <linux/slab.h>
#include <linux/string.h>
#include <linux/uaccess.h>

#define DEV_NAME		"mychar"
#define DEFAULT_BUF_SIZE	256

/* ioctl 命令：magic 'k'，用户态测试程序必须使用同样的定义 */
#define MYCHAR_IOC_MAGIC	'k'
#define MYCHAR_IOC_GET_SIZE	_IOR(MYCHAR_IOC_MAGIC, 1, int)
#define MYCHAR_IOC_GET_OPENS	_IOR(MYCHAR_IOC_MAGIC, 2, int)
#define MYCHAR_IOC_CLEAR	_IO(MYCHAR_IOC_MAGIC, 3)

static dev_t mychar_dev;
static struct cdev mychar_cdev;
static struct class *mychar_class;
static struct device *mychar_device;

static char *mychar_buf;
static unsigned int buf_size = DEFAULT_BUF_SIZE;
module_param(buf_size, uint, 0444);
MODULE_PARM_DESC(buf_size, "Size of the internal buffer (16-4096)");

static DEFINE_MUTEX(mychar_lock);
static atomic_t mychar_opens = ATOMIC_INIT(0);

static int mychar_open(struct inode *inode, struct file *file)
{
	atomic_inc(&mychar_opens);
	pr_info("mychar: open by %s (pid %d), opens=%d\n",
		current->comm, current->pid, atomic_read(&mychar_opens));
	return 0;
}

static int mychar_release(struct inode *inode, struct file *file)
{
	atomic_dec(&mychar_opens);
	pr_info("mychar: release, opens=%d\n", atomic_read(&mychar_opens));
	return 0;
}

static ssize_t mychar_read(struct file *file, char __user *ubuf,
			   size_t len, loff_t *ppos)
{
	size_t avail, n, count;
	int ret;

	if (*ppos >= buf_size)
		return 0;

	mutex_lock(&mychar_lock);
	avail = buf_size - *ppos;
	n = strnlen(mychar_buf + *ppos, avail);
	if (n == 0) {
		mutex_unlock(&mychar_lock);
		return 0;
	}
	count = min_t(size_t, len, n);
	ret = copy_to_user(ubuf, mychar_buf + *ppos, count);
	mutex_unlock(&mychar_lock);

	if (ret)
		return -EFAULT;

	*ppos += count;
	return count;
}

static ssize_t mychar_write(struct file *file, const char __user *ubuf,
			    size_t len, loff_t *ppos)
{
	size_t count = min_t(size_t, len, (size_t)buf_size);
	int ret;

	if (!count)
		return 0;

	mutex_lock(&mychar_lock);
	ret = copy_from_user(mychar_buf, ubuf, count);
	if (!ret) {
		if (count < buf_size)
			mychar_buf[count] = '\0';
		*ppos = 0;
	}
	mutex_unlock(&mychar_lock);

	if (ret)
		return -EFAULT;

	return count;
}

static long mychar_ioctl(struct file *file, unsigned int cmd,
			 unsigned long arg)
{
	int value;

	switch (cmd) {
	case MYCHAR_IOC_GET_SIZE:
		value = buf_size;
		if (copy_to_user((int __user *)arg, &value, sizeof(value)))
			return -EFAULT;
		return 0;

	case MYCHAR_IOC_GET_OPENS:
		value = atomic_read(&mychar_opens);
		if (copy_to_user((int __user *)arg, &value, sizeof(value)))
			return -EFAULT;
		return 0;

	case MYCHAR_IOC_CLEAR:
		mutex_lock(&mychar_lock);
		memset(mychar_buf, 0, buf_size);
		mutex_unlock(&mychar_lock);
		return 0;

	default:
		return -ENOTTY;
	}
}

static const struct file_operations mychar_fops = {
	.owner		= THIS_MODULE,
	.open		= mychar_open,
	.release	= mychar_release,
	.read		= mychar_read,
	.write		= mychar_write,
	.unlocked_ioctl	= mychar_ioctl,
	.llseek		= no_llseek,
};

static int __init mychar_init(void)
{
	int ret;

	if (buf_size < 16)
		buf_size = 16;
	if (buf_size > 4096)
		buf_size = 4096;

	mychar_buf = kzalloc(buf_size, GFP_KERNEL);
	if (!mychar_buf)
		return -ENOMEM;

	ret = alloc_chrdev_region(&mychar_dev, 0, 1, DEV_NAME);
	if (ret) {
		pr_err("mychar: alloc_chrdev_region failed: %d\n", ret);
		goto err_free;
	}

	cdev_init(&mychar_cdev, &mychar_fops);
	ret = cdev_add(&mychar_cdev, mychar_dev, 1);
	if (ret) {
		pr_err("mychar: cdev_add failed: %d\n", ret);
		goto err_unregister;
	}

	mychar_class = class_create(THIS_MODULE, DEV_NAME);
	if (IS_ERR(mychar_class)) {
		ret = PTR_ERR(mychar_class);
		pr_err("mychar: class_create failed: %d\n", ret);
		goto err_cdev;
	}

	mychar_device = device_create(mychar_class, NULL, mychar_dev,
				      NULL, DEV_NAME);
	if (IS_ERR(mychar_device)) {
		ret = PTR_ERR(mychar_device);
		pr_err("mychar: device_create failed: %d\n", ret);
		goto err_class;
	}

	pr_info("mychar: loaded, major=%d, minor=%d, buf_size=%u\n",
		MAJOR(mychar_dev), MINOR(mychar_dev), buf_size);
	return 0;

err_class:
	class_destroy(mychar_class);
err_cdev:
	cdev_del(&mychar_cdev);
err_unregister:
	unregister_chrdev_region(mychar_dev, 1);
err_free:
	kfree(mychar_buf);
	return ret;
}

static void __exit mychar_exit(void)
{
	device_destroy(mychar_class, mychar_dev);
	class_destroy(mychar_class);
	cdev_del(&mychar_cdev);
	unregister_chrdev_region(mychar_dev, 1);
	kfree(mychar_buf);
	pr_info("mychar: unloaded\n");
}

module_init(mychar_init);
module_exit(mychar_exit);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("XinRuLiuShui");
MODULE_DESCRIPTION("RK3506 character device demo");
MODULE_VERSION("0.1");

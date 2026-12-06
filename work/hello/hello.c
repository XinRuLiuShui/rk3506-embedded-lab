#include <stdio.h>
#include <sys/utsname.h>

int main(void)
{
    struct utsname u;

    if (uname(&u) == 0)
        printf("Hello from %s (%s %s)\n", u.nodename, u.sysname, u.release);
    else
        printf("Hello from RK3506\n");

    return 0;
}

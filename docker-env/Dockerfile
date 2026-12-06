# RK3506 Linux SDK build environment
# Base image matches Rockchip's validated host: Ubuntu 22.04 (jammy)
#
# Based on the official Dockerfile reference in
#   <SDK>/docs/en/Linux/Docker/Rockchip_Developer_Guide_Linux_Docker_Deploy_EN.pdf
# with additional host tools required by the RK3506 SDK (fakeroot, zstd, mtools...).

FROM ubuntu:22.04

ARG DEBIAN_FRONTEND=noninteractive
ARG USER_UID=1000
ARG USER_GID=1000

# Tsinghua mirror is reachable from this host; switch if needed.
# Plain HTTP on purpose: the base image has no ca-certificates until the
# first apt run, so HTTPS sources fail certificate verification.
RUN set -eux; \
    printf '%s\n' \
      'deb http://mirrors.tuna.tsinghua.edu.cn/ubuntu/ jammy main restricted universe multiverse' \
      'deb http://mirrors.tuna.tsinghua.edu.cn/ubuntu/ jammy-updates main restricted universe multiverse' \
      'deb http://mirrors.tuna.tsinghua.edu.cn/ubuntu/ jammy-backports main restricted universe multiverse' \
      'deb http://mirrors.tuna.tsinghua.edu.cn/ubuntu/ jammy-security main restricted universe multiverse' \
      > /etc/apt/sources.list; \
    dpkg --add-architecture i386; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        autoconf \
        automake \
        bc \
        binfmt-support \
        bison \
        bsdmainutils \
        build-essential \
        bzip2 \
        ca-certificates \
        chrpath \
        cmake \
        cpio \
        cpp-aarch64-linux-gnu \
        curl \
        device-tree-compiler \
        diffstat \
        dosfstools \
        e2fsprogs \
        expat \
        expect \
        expect-dev \
        fakeroot \
        fdisk \
        file \
        flex \
        gawk \
        gcc-multilib \
        g++-multilib \
        gettext \
        git \
        gpgv2 \
        iputils-ping \
        libtool \
        libc6:i386 \
        libegl1-mesa \
        libelf-dev \
        libgmp-dev \
        libgucharmap-2-90-dev \
        liblz4-tool \
        libmpc-dev \
        libncurses-dev \
        libncurses5 \
        libsdl1.2-dev \
        libsqlite3-dev \
        libssl-dev \
        libstdc++6:i386 \
        libusb-1.0-0 \
        locales \
        live-build \
        lz4 \
        lzop \
        mesa-common-dev \
        minicom \
        mtools \
        net-tools \
        netcat-openbsd \
        patchelf \
        pkg-config \
        picocom \
        pigz \
        python-is-python3 \
        python2 \
        python2-dev \
        python3 \
        python3-dev \
        python3-distutils \
        python3-git \
        python3-jinja2 \
        python3-pexpect \
        python3-pip \
        python3-pyelftools \
        python3-requests \
        python3-setuptools \
        python3-subunit \
        python3-venv \
        python3-yaml \
        qemu-user-static \
        repo \
        rsync \
        socat \
        ssh \
        strace \
        sudo \
        swig \
        texinfo \
        time \
        tree \
        unzip \
        usbutils \
        vim \
        wget \
        xz-utils \
        zip \
        zlib1g:i386 \
        zstd; \
    rm -rf /var/lib/apt/lists/*

# UTF-8 locale (required by some Buildroot/yocto recipes)
RUN sed -i 's/^# *\(en_US.UTF-8\)/\1/' /etc/locale.gen && \
    locale-gen en_US.UTF-8
ENV LANG=en_US.UTF-8 \
    LC_ALL=en_US.UTF-8 \
    LANGUAGE=en_US:en

# Build user with the host UID/GID so files in the bind-mounted SDK stay
# owned by the host user (uid 1000). The base image ships an 'ubuntu' user
# occupying 1000, so remove it first.
RUN set -eux; \
    userdel -r ubuntu 2>/dev/null || true; \
    groupdel ubuntu 2>/dev/null || true; \
    groupadd -g "${USER_GID}" rk; \
    useradd -m -d /home/rk -u "${USER_UID}" -g "${USER_GID}" \
            -s /bin/bash -c 'rk user' rk; \
    echo 'rk ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/rk; \
    chmod 0440 /etc/sudoers.d/rk; \
    git config --system --add safe.directory '*'

USER rk
WORKDIR /home/rk
ENV HOME=/home/rk \
    SHELL=/bin/bash

CMD ["/bin/bash"]

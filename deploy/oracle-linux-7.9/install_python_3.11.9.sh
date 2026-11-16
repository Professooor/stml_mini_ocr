#!/usr/bin/env bash
# Build Python 3.11.9 on Oracle Linux 7.9 (it has no package for it).
#
#   sudo bash deploy/oracle-linux-7.9/install_python_3.11.9.sh
#
# Result: /opt/python-3.11.9/bin/python3.11
# The system Python that yum uses is NOT touched ("make altinstall").
# Python 3.11 needs OpenSSL 1.1.1; Oracle Linux 7 has 1.0.2, so openssl11 is installed next to it.
#
# Needs internet (yum + python.org). On a server without internet, copy Python-3.11.9.tgz
# into /usr/local/src first; the yum packages must then come from your local yum mirror.
set -euo pipefail

VERSION="3.11.9"
SHA256="e7de3240a8bc2b1e1ba5c81bf943f06861ff494b69fda990ce2722a504c6153d"
PREFIX="/opt/python-$VERSION"

if [ "$(id -u)" -ne 0 ]; then
    echo "Run as root: sudo bash $0" >&2
    exit 1
fi

echo "== 1. Build tools and libraries"
yum install -y oracle-epel-release-el7 yum-utils
yum-config-manager --enable ol7_latest ol7_optional_latest ol7_developer_EPEL > /dev/null
yum install -y gcc make pkgconfig wget tar xz \
    zlib-devel bzip2-devel xz-devel libffi-devel readline-devel sqlite-devel \
    ncurses-devel gdbm-devel tk-devel libuuid-devel expat-devel \
    openssl11 openssl11-devel

echo "== 2. Python $VERSION source"
mkdir -p /usr/local/src
cd /usr/local/src
if [ ! -f "Python-$VERSION.tgz" ]; then
    wget "https://www.python.org/ftp/python/$VERSION/Python-$VERSION.tgz"
fi
echo "$SHA256  Python-$VERSION.tgz" | sha256sum -c -
rm -rf "Python-$VERSION"
tar -xzf "Python-$VERSION.tgz"
cd "Python-$VERSION"

echo "== 3. Build (several minutes)"
sed -i 's/PKG_CONFIG openssl /PKG_CONFIG openssl11 /g' configure     # use OpenSSL 1.1.1, not 1.0.2
./configure --prefix="$PREFIX" --with-ensurepip=install
make -j"$(nproc)"
make altinstall

echo "== 4. Check"
"$PREFIX/bin/python3.11" -c "import platform, ssl, sqlite3, lzma, bz2, ctypes; print('Python', platform.python_version(), '|', ssl.OPENSSL_VERSION)"
echo "Done: $PREFIX/bin/python3.11"

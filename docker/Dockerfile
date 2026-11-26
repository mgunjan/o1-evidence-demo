# Open-source NETCONF target for the "same state, different history" test pack.
# netopeer2 + sysrepo, pinned to the commits the published results were produced with.
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      git cmake build-essential pkg-config ca-certificates \
      libpcre2-dev libssh-dev libssl-dev libcurl4-openssl-dev libpam0g-dev \
      python3 python3-pip procps && rm -rf /var/lib/apt/lists/*

ARG LIBYANG=bb0d55f
ARG LIBNETCONF2=33056f7
ARG SYSREPO=64d9a3a
ARG NETOPEER2=f196f34
WORKDIR /src
RUN set -e; \
    clone() { git clone -q -b devel https://github.com/$1 $2 && git -C $2 checkout -q $3; }; \
    clone CESNET/libyang libyang $LIBYANG; \
    clone CESNET/libnetconf2 libnetconf2 $LIBNETCONF2; \
    clone sysrepo/sysrepo sysrepo $SYSREPO; \
    clone CESNET/netopeer2 netopeer2 $NETOPEER2; \
    for d in libyang libnetconf2 sysrepo netopeer2; do \
      mkdir -p $d/build && cd $d/build && \
      cmake -DCMAKE_BUILD_TYPE=Release -DENABLE_TESTS=OFF .. >/dev/null && \
      make -j"$(nproc)" >/dev/null && make install >/dev/null && ldconfig && cd /src; \
    done; \
    for d in libyang libnetconf2 sysrepo netopeer2; do echo "$d $(git -C $d rev-parse --short HEAD)"; done > /VERSIONS

RUN pip3 install --break-system-packages --no-cache-dir ncclient==0.7.1

WORKDIR /demo
COPY yang/ yang/
COPY docker/configure.sh docker/entrypoint.sh ./docker/
RUN bash docker/configure.sh
COPY o1demo.py agent.py DECISION_RULE.md ./
ENTRYPOINT ["bash", "/demo/docker/entrypoint.sh"]
CMD ["python3", "o1demo.py"]

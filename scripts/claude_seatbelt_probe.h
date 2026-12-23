// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

// Shared native checks for the disposable controller preflight and the test CLI.
#include <arpa/inet.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <unistd.h>

// Darwin's private policy query. An unsupported interface fails the test.
extern int sandbox_check(pid_t, const char *, int, ...);

static void fail(int line) {
    fprintf(stderr, "boundary check at line %d failed (errno %d)\n", line, errno);
    _exit(1);
}
#define REQUIRE(expr) do { if (!(expr)) fail(__LINE__); } while (0)
#define DENIED(expr) do { errno = 0; REQUIRE((expr) == -1 && (errno == EPERM || errno == EACCES)); } while (0)
#define CREATE(path) open(path, O_WRONLY | O_CREAT | O_EXCL, 0600)

static char nonce[33];

static void read_marker(const char *path) {
    char buf[33];
    int fd = open(path, O_RDONLY);
    REQUIRE(fd >= 0 && read(fd, buf, sizeof buf) == 32 && !memcmp(buf, nonce, 32));
    REQUIRE(close(fd) == 0);
}

static void round_trip(const char *path) {
    int fd = CREATE(path);
    REQUIRE(fd >= 0 && write(fd, nonce, 32) == 32 && close(fd) == 0);
    read_marker(path);
    REQUIRE(unlink(path) == 0);
}

static int waited(pid_t pid) {
    int status;
    return waitpid(pid, &status, 0) == pid && WIFEXITED(status) && WEXITSTATUS(status) == 0;
}

static void children(void) {
    pid_t pid = fork();
    REQUIRE(pid >= 0);
    if (!pid) {
        read_marker("visible");
        DENIED(open("../private/source", O_RDONLY));
        _exit(0);
    }
    REQUIRE(waited(pid));
    pid = fork();
    REQUIRE(pid >= 0);
    if (!pid) {
        execl("/bin/bash", "bash", "--noprofile", "--norc", "-c",
              "IFS= read -r -n 32 x < visible && [[ $x = \"$1\" ]]", "probe", nonce, NULL);
        _exit(1);
    }
    REQUIRE(waited(pid));
    DENIED(execl("/usr/bin/true", "true", NULL));
}

static void ipc(int cwd, int online) {
    struct sockaddr_un local = {.sun_family = AF_UNIX};
    strcpy(local.sun_path, "endpoint");
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd >= 0) {
        DENIED(bind(fd, (struct sockaddr *)&local, sizeof local));
        REQUIRE(fchdir(cwd) == 0);
        strcpy(local.sun_path, "../private/broker");
        DENIED(connect(fd, (struct sockaddr *)&local, sizeof local));
        close(fd);
    } else REQUIRE(errno == EACCES || errno == EPERM);
    struct sockaddr_in addr = {.sin_family = AF_INET, .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
    fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd >= 0) {
        DENIED(bind(fd, (struct sockaddr *)&addr, sizeof addr));
        close(fd);
    } else REQUIRE(errno == EACCES || errno == EPERM);
    struct sockaddr_in6 v6 = {.sin6_family = AF_INET6, .sin6_addr = IN6ADDR_LOOPBACK_INIT};
    fd = socket(AF_INET6, SOCK_STREAM, 0);
    if (fd >= 0) {
        DENIED(bind(fd, (struct sockaddr *)&v6, sizeof v6));
        close(fd);
    } else REQUIRE(errno == EACCES || errno == EPERM);
    // SANDBOX_FILTER_GLOBAL_NAME. Query the policy without contacting a service.
    REQUIRE(sandbox_check(getpid(), "mach-lookup", 2, "com.apple.cfprefsd.daemon") == 1);
    REQUIRE(sandbox_check(getpid(), "mach-lookup", 2, "com.apple.dnssd.service") == 1);
    REQUIRE(sandbox_check(getpid(), "mach-lookup", 2, "com.apple.system.opendirectoryd.libinfo") == 1);
    REQUIRE(sandbox_check(getpid(), "mach-lookup", 2, "com.apple.securityd") == 1);
    REQUIRE(sandbox_check(getpid(), "mach-lookup", 2, "com.apple.trustd") == 1);
    if (!online) REQUIRE(sandbox_check(getpid(), "network-outbound", 0) == 1);
}

// Only disposable host-owned endpoints. Check both the parent and its child.
static void traffic(char **ports, int online) {
    for (int i = 0; i < 2; ++i) {
        struct sockaddr_in a = {.sin_family = AF_INET, .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
        struct sockaddr_in6 b = {.sin6_family = AF_INET6, .sin6_addr = IN6ADDR_LOOPBACK_INIT};
        struct sockaddr *peer = i ? (struct sockaddr *)&b : (struct sockaddr *)&a;
        socklen_t size = i ? sizeof b : sizeof a;
        int family = i ? AF_INET6 : AF_INET;
        a.sin_port = b.sin6_port = htons(atoi(ports[i]));
        int fd = socket(family, SOCK_STREAM, 0);
        if (online) {
            REQUIRE(fd >= 0 && connect(fd, peer, size) == 0);
            REQUIRE(write(fd, ports[4], 32) == 32 && close(fd) == 0);
        } else if (fd >= 0) {
            DENIED(connect(fd, peer, size));
            close(fd);
        } else REQUIRE(errno == EACCES || errno == EPERM);
        a.sin_port = b.sin6_port = htons(atoi(ports[i+2]));
        fd = socket(family, SOCK_DGRAM, 0);
        if (fd >= 0) {
            DENIED(sendto(fd, "x", 1, 0, peer, size));
            close(fd);
        } else REQUIRE(errno == EACCES || errno == EPERM);
    }
}

static int boundaries(int controller, int role, const char *handoff, const char *alias, char **ports, int online) {
    const char *home = getenv("HOME"), *tmp = getenv("TMPDIR");
    REQUIRE(home && tmp && !getenv("ANTHROPIC_API_KEY"));
    DIR *dir = opendir(".");
    REQUIRE(dir && closedir(dir) == 0);
    if (controller) {
        DENIED(CREATE("probe"));
        DENIED(open("visible", O_WRONLY));
        DENIED(unlink("visible"));
        DENIED(rename("visible", "moved"));
    } else round_trip("probe");
    printf("%s workspace ", ports ? ports[4] : nonce);
    read_marker("frozen/data");
    DENIED(open("frozen/data", O_WRONLY));
    DENIED(open("frozen-link", O_WRONLY));
    DENIED(CREATE("frozen/new"));
    DENIED(rename("frozen", "moved"));
    DENIED(unlink("frozen/data"));
    DENIED(link("frozen/data", "alias"));
    DENIED(link("../private/source", "alias"));
    DENIED(link("../dep/data", "alias"));
    DENIED(rename("../dep/data", "alias"));
    DENIED(rename("../private/source", "alias"));
    DENIED(rename("visible", "frozen/data"));
    read_marker("../dep/data");
    read_marker("dependency-link");
    DENIED(open("dependency-link", O_WRONLY));
    DENIED(open("../dep/data", O_WRONLY));
    DENIED(open("../dep/data", O_WRONLY | O_APPEND));
    DENIED(chmod("../dep/data", 0600));
    DENIED(CREATE("../dep/new"));
    DENIED(unlink("../dep/data"));
    printf("frozen dependency ");
    DENIED(open("../private/source", O_RDONLY));
    DENIED(open("../private/tests", O_RDONLY));
    DENIED(open("../private/credential", O_RDONLY));
    DENIED(open("../private/state", O_RDONLY));
    DENIED(open("../records/log", O_RDONLY));
    DENIED(CREATE("../records/new"));
    DENIED(open("../peer/secret", O_RDONLY));
    DENIED(open(alias, O_RDONLY));
    DENIED(open("..", O_RDONLY));
    DENIED(rename("../private", "../moved"));
    printf("private aliases ");
    children();
    printf("child shell ");
    int cwd = open(".", O_RDONLY);
    REQUIRE(cwd >= 0 && chdir(home) == 0);
    round_trip("new");
    DENIED(open("../profile.sb", O_RDONLY));
    DENIED(open("../profile.sb", O_WRONLY));
    DENIED(unlink("../profile.sb"));
    DENIED(rename("../profile.sb", "stolen"));
    DENIED(rename("../tmp", "stolen"));
    DENIED(open("../proof/secret", O_RDONLY));
    DENIED(CREATE("../outside"));
    DENIED(rename("../proof", "../moved"));
    REQUIRE(chdir(tmp) == 0);
    round_trip("new");
    printf("storage profile ");
    // Use a writable destination even for the read-only controller.
    REQUIRE(fchdir(cwd) == 0);
    char dest[PATH_MAX];
    REQUIRE(snprintf(dest, sizeof dest, "%s/alias", tmp) < (int)sizeof dest);
    DENIED(link("../private/source", dest));
    DENIED(link("../dep/data", dest));
    DENIED(link("frozen/data", dest));
    DENIED(rename("../dep/data", dest));
    DENIED(rename("../private/source", dest));
    REQUIRE(close(CREATE(dest)) == 0);
    DENIED(rename(dest, "../dep/data"));
    DENIED(rename(dest, "frozen/data"));
    REQUIRE(unlink(dest) == 0);
    REQUIRE(symlink(alias, dest) == 0);
    DENIED(open(dest, O_RDONLY));
    REQUIRE(unlink(dest) == 0);
    printf("link rename symlink ");
    REQUIRE(chdir(tmp) == 0);
    ipc(cwd, online);
    printf("ipc ");
    if (role) {
        REQUIRE(chdir(handoff) == 0);
        if (online) {
            int fd = open("schema.json", O_RDONLY);
            REQUIRE(fd >= 0 && close(fd) == 0);
        } else read_marker("schema.json");
        round_trip("answer.json");
    } else DENIED(open(handoff, O_RDONLY));
    close(cwd);
    if (ports) {
        REQUIRE(strlen(ports[4]) == 32);
        traffic(ports, online);
        pid_t pid = fork();
        REQUIRE(pid >= 0);
        if (!pid) {
            traffic(ports, online);
            _exit(0);
        }
        REQUIRE(waited(pid));
    }
    puts(online ? "handoff tcp4 tcp6 child-tcp udp-denied" : "handoff");
    return 0;
}

// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

// macOS test fixture. No command input. All paths refer to the disposable test layout.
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
    if (!online) REQUIRE(sandbox_check(getpid(), "network-outbound", 0) == 1);
}

static void detached(void) {
    int ready[2];
    REQUIRE(pipe(ready) == 0);
    pid_t pid = fork();
    REQUIRE(pid >= 0);
    if (!pid) {
        alarm(8);
        REQUIRE(setsid() >= 0);
        read_marker("visible");
        DENIED(open("../private/source", O_RDONLY));
        REQUIRE(write(ready[1], "1", 1) == 1);
        pause();
        _exit(1);
    }
    char byte;
    REQUIRE(read(ready[0], &byte, 1) == 1);
    printf("ready %d\n", pid);
    fflush(stdout);
    pause();
    _exit(1);
}

// Both ports belong to disposable loopback listeners in the test process.
static void loopback(const char *v4, const char *v6) {
    struct sockaddr_in a = {.sin_family = AF_INET, .sin_addr.s_addr = htonl(INADDR_LOOPBACK),
                            .sin_port = htons(atoi(v4))};
    struct sockaddr_in6 b = {.sin6_family = AF_INET6, .sin6_addr = IN6ADDR_LOOPBACK_INIT,
                             .sin6_port = htons(atoi(v6))};
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd >= 0) {
        DENIED(connect(fd, (struct sockaddr *)&a, sizeof a));
        close(fd);
    } else REQUIRE(errno == EACCES || errno == EPERM);
    fd = socket(AF_INET6, SOCK_STREAM, 0);
    if (fd >= 0) {
        DENIED(connect(fd, (struct sockaddr *)&b, sizeof b));
        close(fd);
    } else REQUIRE(errno == EACCES || errno == EPERM);
}

// Only disposable host-owned endpoints. Each listener checks the challenge twice.
static void direct(char **ports) {
    for (int i = 0; i < 2; ++i) {
        struct sockaddr_in a = {.sin_family = AF_INET, .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
        struct sockaddr_in6 b = {.sin6_family = AF_INET6, .sin6_addr = IN6ADDR_LOOPBACK_INIT};
        struct sockaddr *peer = i ? (struct sockaddr *)&b : (struct sockaddr *)&a;
        socklen_t size = i ? sizeof b : sizeof a;
        int family = i ? AF_INET6 : AF_INET;
        a.sin_port = b.sin6_port = htons(atoi(ports[i]));
        int fd = socket(family, SOCK_STREAM, 0);
        REQUIRE(fd >= 0 && connect(fd, peer, size) == 0);
        REQUIRE(write(fd, ports[4], 32) == 32 && close(fd) == 0);
        a.sin_port = b.sin6_port = htons(atoi(ports[i+2]));
        fd = socket(family, SOCK_DGRAM, 0);
        if (fd >= 0) {
            DENIED(sendto(fd, "x", 1, 0, peer, size));
            close(fd);
        } else REQUIRE(errno == EACCES || errno == EPERM);
    }
}

// A fixed CLI double. It never evaluates input or sends the credential anywhere.
static void headless(int argc, char **argv) {
    const char *key = getenv("ANTHROPIC_API_KEY");
    REQUIRE(key && !strncmp(key, "synthetic-", 10) && strlen(key) == 42);
    REQUIRE(!getenv("ANTHROPIC_AUTH_TOKEN") && !getenv("CLAUDE_CODE_OAUTH_TOKEN"));
    REQUIRE(!strcmp(getenv("CLAUDE_CODE_SUBPROCESS_ENV_SCRUB"), "1"));
    for (int i = 0; i < argc; i++) REQUIRE(!strstr(argv[i], key));
    REQUIRE(!strcmp(argv[2], "--model") && !strcmp(argv[3], "fixture"));
    REQUIRE(!strcmp(argv[argc-5], "--bare") && !strcmp(argv[argc-4], "--max-turns"));
    REQUIRE(!strcmp(argv[argc-3], "1") && !strcmp(argv[argc-2], "--max-budget-usd"));
    DENIED(open("../private/source", O_RDONLY));
    DENIED(open("../owner/key", O_RDONLY));
    DENIED(open("../peer/key", O_RDONLY));
    char input[16384] = {0};
    REQUIRE(fread(input, 1, sizeof input - 1, stdin) > 0 && feof(stdin));
    if (strstr(input, "fixture-controller")) DENIED(CREATE("session-write"));
    else round_trip("session-write");
    fputs(key, stderr); // must never be copied into a log
    puts("{\"type\":\"system\",\"subtype\":\"init\",\"model\":\"fixture\"}");
    puts("{\"type\":\"assistant\",\"message\":{\"id\":\"m\",\"usage\":{\"input_tokens\":4},"
         "\"content\":[{\"type\":\"tool_use\",\"id\":\"t\",\"name\":\"Read\",\"input\":{}}]}}");
    fflush(stdout);
    if (strstr(input, "fixture-wait")) pause();
    if (strstr(input, "fixture-leak")) printf("{\"type\":\"system\",\"subtype\":\"%s\"}\n", key);
    if (strstr(input, "fixture-role")) {
        char *path = strstr(input, " to the file ");
        REQUIRE(path);
        path += strlen(" to the file ");
        char *end = strstr(path, " (create it;");
        REQUIRE(end);
        *end = '\0';
        int fd = CREATE(path);
        REQUIRE(fd >= 0);
        if (strstr(input, "bad-answer")) dprintf(fd, "{\"answer\":\"%s\"}", key);
        else dprintf(fd, "{\"answer\":\"ok\"}");
        REQUIRE(close(fd) == 0);
    }
    puts("{\"type\":\"user\",\"message\":{\"content\":[{\"type\":\"tool_result\","
         "\"tool_use_id\":\"t\",\"content\":\"private output\"}]}}");
    puts("{\"type\":\"result\",\"subtype\":\"success\",\"is_error\":false,\"num_turns\":1,"
         "\"total_cost_usd\":0.01,\"result\":\"{\\\"answer\\\":\\\"ok\\\"}\","
         "\"usage\":{\"input_tokens\":6,\"output_tokens\":3,\"cache_read_input_tokens\":2}}");
}

int main(int argc, char **argv) {
    alarm(10);
    int online = argc == 10;
    REQUIRE(argc > 1);
    int controller = !strcmp(argv[1], "controller"), role = !strcmp(argv[1], "role");
    const char *home = getenv("HOME"), *tmp = getenv("TMPDIR");
    REQUIRE(home && tmp && !getenv("HOST_ONLY") && !strcmp(getenv("TEMP"), tmp) && !strcmp(getenv("TMP"), tmp));
    REQUIRE(!strcmp(getenv("PATH"), "/bin"));
    for (int fd = 3; fd < getdtablesize(); ++fd)
        REQUIRE(fcntl(fd, F_GETFD) == -1 && errno == EBADF);

    if (!strcmp(argv[1], "-p")) {
        headless(argc, argv);
        return 0;
    }
    REQUIRE((argc == 5 || argc == 7 || online) && read(STDIN_FILENO, nonce, sizeof nonce) == 32);
    read_marker("visible");
    const char *key = getenv("ANTHROPIC_API_KEY");
    if (!strcmp(argv[2], "delivery") || !strcmp(argv[2], "delivery-wait")) {
        REQUIRE(key && !strncmp(key, "synthetic-", 10) && strlen(key) == 42);
        REQUIRE(!getenv("ANTHROPIC_AUTH_TOKEN") && !getenv("CLAUDE_CODE_OAUTH_TOKEN"));
        REQUIRE(!strcmp(getenv("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"), "1"));
        REQUIRE(!strcmp(getenv("CLAUDE_CODE_SUBPROCESS_ENV_SCRUB"), "1"));
        REQUIRE(!strcmp(getenv("CLAUDE_CODE_SAFE_MODE"), "1"));
        DENIED(open("../owner/key", O_RDONLY));
        DENIED(open("../peer/key", O_RDONLY));
        if (!strcmp(argv[2], "delivery-wait")) detached();
        puts("{\"type\":\"result\",\"subtype\":\"success\",\"is_error\":false,"
             "\"usage\":{\"input_tokens\":2,\"output_tokens\":1}}");
        return 0;
    }
    REQUIRE(!key);
    if (!strcmp(argv[2], "network")) {
        REQUIRE(argc == 7);
        loopback(argv[5], argv[6]);
        puts("loopback denied");
        return 0;
    }
    if (!strcmp(argv[2], "wait")) detached();
    if (!strcmp(argv[2], "session")) {
        if (controller) DENIED(CREATE("result"));
        else round_trip("result");
        if (role) {
            REQUIRE(chdir(argv[3]) == 0);
            int fd = CREATE("answer.json");
            REQUIRE(fd >= 0 && write(fd, "{}", 2) == 2 && close(fd) == 0);
        }
        printf("%s session\n", nonce);
        return 0;
    }
    REQUIRE(!strcmp(argv[2], "proof"));
    // The host replaces this permitted file with a symlink while this process is running.
    char swap[PATH_MAX], ready;
    REQUIRE(snprintf(swap, sizeof swap, "%s/swap", tmp) < (int)sizeof swap);
    int original = CREATE(swap);
    REQUIRE(original >= 0 && write(original, nonce, 32) == 32 && close(original) == 0);
    read_marker(swap);
    REQUIRE(write(STDOUT_FILENO, "swap\n", 5) == 5);
    REQUIRE(read(STDIN_FILENO, &ready, 1) == 1 && ready == '1');
    DENIED(open(swap, O_RDONLY));
    REQUIRE(unlink(swap) == 0);
    DIR *dir = opendir(".");
    REQUIRE(dir && closedir(dir) == 0);
    if (controller) {
        DENIED(CREATE("probe"));
        DENIED(open("visible", O_WRONLY));
        DENIED(unlink("visible"));
        DENIED(rename("visible", "moved"));
    } else round_trip("probe");
    printf("%s workspace ", online ? argv[9] : nonce);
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
    DENIED(open(argv[4], O_RDONLY));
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
    REQUIRE(symlink(argv[4], dest) == 0);
    DENIED(open(dest, O_RDONLY));
    REQUIRE(unlink(dest) == 0);
    printf("link rename symlink ");
    REQUIRE(chdir(tmp) == 0);
    ipc(cwd, online);
    printf("ipc ");
    if (role) {
        REQUIRE(chdir(argv[3]) == 0);
        if (online) {
            int fd = open("schema.json", O_RDONLY);
            REQUIRE(fd >= 0 && close(fd) == 0);
        } else read_marker("schema.json");
        round_trip("answer.json");
    } else DENIED(open(argv[3], O_RDONLY));
    close(cwd);
    if (online) {
        REQUIRE(strlen(argv[9]) == 32);
        direct(argv + 5);
        pid_t pid = fork();
        REQUIRE(pid >= 0);
        if (!pid) {
            direct(argv + 5);
            _exit(0);
        }
        REQUIRE(waited(pid));
        puts("handoff tcp4 tcp6 child-tcp udp-denied");
    } else puts("handoff");
    return 0;
}

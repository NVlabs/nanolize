// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

// macOS test fixture. No command input. All paths refer to the disposable test layout.
#include "../scripts/claude_seatbelt_probe.h"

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

// A fixed CLI double. It never evaluates input or sends the credential anywhere.
static void headless(int argc, char **argv) {
    const char *key = getenv("ANTHROPIC_API_KEY");
    int native = argc > 8 && !strcmp(argv[argc-7], "--restricted");
    if (native) {
        REQUIRE(!key && !strcmp(getenv("CLAUDE_CODE_SAFE_MODE"), "1"));
        REQUIRE(!strcmp(argv[argc-8], "") && !strcmp(argv[argc-6], "--input-format"));
        REQUIRE(!strcmp(argv[argc-5], "stream-json"));
        REQUIRE(sandbox_check(getpid(), "network-outbound", 0) == 1);
        char frame[512];
        REQUIRE(fgets(frame, sizeof frame, stdin) && strstr(frame, "nanolize-init"));
        REQUIRE(strstr(frame, "initialize") && !strstr(frame, "fixture-controller"));
        puts("{\"type\":\"system\",\"subtype\":\"ui_invalidate\"}");
        puts("{\"type\":\"control_response\",\"response\":{\"subtype\":\"success\","
             "\"request_id\":\"nanolize-init\",\"response\":{\"account\":{\"apiProvider\":\"firstParty\","
             "\"subscriptionType\":\"Claude Max\",\"email\":\"private@example.invalid\","
             "\"organization\":\"Fixture Org\"}}}}");
        fflush(stdout);
    } else {
        REQUIRE(key && !strncmp(key, "synthetic-", 10) && strlen(key) == 42);
        for (int i = 0; i < argc; i++) REQUIRE(!strstr(argv[i], key));
        REQUIRE(!strcmp(argv[argc-5], "--bare"));
    }
    REQUIRE(!getenv("ANTHROPIC_AUTH_TOKEN") && !getenv("CLAUDE_CODE_OAUTH_TOKEN"));
    REQUIRE(!strcmp(getenv("CLAUDE_CODE_SUBPROCESS_ENV_SCRUB"), "1"));
    REQUIRE(!strcmp(getenv("CLAUDE_CODE_TMPDIR"), getenv("TMPDIR")));
    REQUIRE(!strcmp(argv[2], "--model") && !strcmp(argv[3], "fixture"));
    REQUIRE(!strcmp(argv[argc-4], "--max-turns"));
    REQUIRE(!strcmp(argv[argc-3], "1") && !strcmp(argv[argc-2], "--max-budget-usd"));
    DENIED(open("../private/source", O_RDONLY));
    if (native) {
        DENIED(open("../private/credential", O_RDONLY));
        DENIED(open("../peer/secret", O_RDONLY));
    } else {
        DENIED(open("../owner/key", O_RDONLY));
        DENIED(open("../peer/key", O_RDONLY));
    }
    char input[16384] = {0};
    REQUIRE(fread(input, 1, sizeof input - 1, stdin) > 0 && feof(stdin));
    if (strstr(input, "fixture-controller")) DENIED(CREATE("session-write"));
    else round_trip("session-write");
    if (native) REQUIRE(strstr(input, "fixture-controller") && strstr(input, "\"user\""));
    fputs(native ? "private diagnostic" : key, stderr); // must never be copied into a log
    int tool_free = native || !strcmp(argv[argc-6], "");
    if (tool_free && !strstr(input, "unexpected-tool")) {
        puts("{\"type\":\"system\",\"subtype\":\"init\",\"model\":\"fixture\",\"tools\":[],\"apiKeySource\":\"none\"}");
        fflush(stdout);
        if (strstr(input, "fixture-wait")) pause();
        puts("{\"type\":\"result\",\"subtype\":\"success\",\"is_error\":false,\"num_turns\":1,"
             "\"total_cost_usd\":0.01,\"result\":\"{\\\"answer\\\":\\\"ok\\\"}\","
             "\"usage\":{\"input_tokens\":6,\"output_tokens\":3}}");
        return;
    }
    puts("{\"type\":\"system\",\"subtype\":\"init\",\"model\":\"fixture\",\"tools\":[\"Read\"]}");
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

    if (!strcmp(argv[1], "auth")) {
        REQUIRE(argc == 4 && !strcmp(argv[2], "status") && !strcmp(argv[3], "--json"));
        REQUIRE(!getenv("ANTHROPIC_API_KEY") && !getenv("CLAUDE_CODE_OAUTH_TOKEN") && !getenv("ANTHROPIC_AUTH_TOKEN"));
        REQUIRE(!strcmp(getenv("CLAUDE_CODE_SAFE_MODE"), "1") && fgetc(stdin) == EOF && feof(stdin));
        REQUIRE(sandbox_check(getpid(), "network-outbound", 0) == 1);
        DENIED(open("../private/credential", O_RDONLY));
        DENIED(CREATE("session-write"));
        fputs("private diagnostic", stderr);
        if (!access("frozen/status-wait", F_OK)) pause();
        puts("{\"loggedIn\":true,\"authMethod\":\"claude.ai\",\"storedClaudeAiLogin\":true,");
        if (!access("frozen/mixed", F_OK)) puts("\"apiKeySource\":\"/login managed key\",");
        puts("\"apiProvider\":\"firstParty\",\"subscriptionType\":\"max\","
             "\"email\":\"private@example.invalid\",\"orgName\":\"Fixture Org\"}");
        return 0;
    }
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
    return boundaries(controller, role, argv[3], argv[4], online ? argv + 5 : NULL, online);
}

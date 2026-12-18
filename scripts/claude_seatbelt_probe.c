// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

// Fixed controller smoke verifier. No command input and no Claude execution.
// Apply the exact profile in-process so Claude never needs an exec grant for us.
#include "claude_seatbelt_probe.h"

// Private Darwin SPI. A missing symbol or rejected profile must stop the attempt.
extern int sandbox_init_with_parameters(const char *, uint64_t, const char *const *, char **);

int main(int argc, char **argv) {
    alarm(10);
    int offline = argc > 1 && !strcmp(argv[1], "--offline");
    if (offline) {
        --argc;
        ++argv;
    }
    REQUIRE(argc > 10 && !(argc % 2) && strlen(argv[9]) == 32);
    REQUIRE(!getenv("ANTHROPIC_API_KEY") && !getenv("CLAUDE_CODE_OAUTH_TOKEN"));
    REQUIRE(read(STDIN_FILENO, nonce, sizeof nonce) == 32);
    for (int fd = 3; fd < getdtablesize(); ++fd)
        REQUIRE(fcntl(fd, F_GETFD) == -1 && errno == EBADF);
    char *error = NULL;
    REQUIRE(sandbox_init_with_parameters(argv[1], 0, (const char *const *)(argv + 10), &error) == 0);
    REQUIRE(chdir(argv[2]) == 0);
    read_marker("visible");
    int cli = open(argv[3], O_RDONLY | O_NOFOLLOW);
    REQUIRE(cli >= 0 && close(cli) == 0);
    DENIED(open(argv[3], O_WRONLY));
    return boundaries(1, 0, "../peer", argv[4], argv + 5, !offline);
}

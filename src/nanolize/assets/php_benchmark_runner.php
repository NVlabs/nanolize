// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

// Nanolize native PHP benchmark runner (embedded into a temporary PHPUnit TestCase wrapper by
// nanolize.php_bench). Measures top-level `bench_*` functions (and optional matching `setup_*`
// functions) in the target `bench_<stem>.timed.php` file using `\hrtime(true)` and `\getrusage()`,
// writing the benchmark_runner.py JSON schema atomically to NANOLIZE_BENCHMARK_REPORT.
$nanolizeRunBenchmark = static function (string $benchFile): void {
    $prefix = 'bench_';
    $setupPrefix = 'setup_';
    $minCalls = 5;
    $longSec = 0.5;
    $longCalls = 3;
    $tries = 3;
    $maxCalls = 1000;
    $defaultWarm = 0.3;
    $warmCallsPerSec = 20000000;

    $report = \getenv('NANOLIZE_BENCHMARK_REPORT');
    if (!\is_string($report) || $report === '') {
        throw new \RuntimeException('nanolize benchmark: NANOLIZE_BENCHMARK_REPORT is not set');
    }
    $rawOptions = \getenv('NANOLIZE_BENCHMARK_OPTIONS');
    $options = (\is_string($rawOptions) && $rawOptions !== '') ? \json_decode($rawOptions, true) : [];
    if (!\is_array($options)) {
        $options = [];
    }
    $given = isset($options['calls']) && \is_array($options['calls']) ? $options['calls'] : [];
    $written = ['schema_version' => 1, 'loaded' => false, 'cases' => []];

    $wall = static function (): float {
        return \hrtime(true) / 1e9;
    };
    $cpu = static function () use ($wall): float {
        if (\function_exists('getrusage')) {
            $ru = \getrusage();
            if (\is_array($ru) && isset($ru['ru_utime.tv_sec'], $ru['ru_stime.tv_sec'])) {
                return (float)($ru['ru_utime.tv_sec'] + $ru['ru_stime.tv_sec'])
                    + (float)(($ru['ru_utime.tv_usec'] ?? 0) + ($ru['ru_stime.tv_usec'] ?? 0)) / 1e6;
            }
        }
        return $wall();
    };
    $marked = static function (): array {
        $found = [];
        $shared = $GLOBALS['__nanolize_slowdown'] ?? null;
        if (\is_array($shared) && isset($shared['files']) && \is_array($shared['files'])) {
            $count = 0;
            foreach ($shared['files'] as $path => $info) {
                if ($count >= 10000) {
                    break;
                }
                if (\is_string($path) && \is_array($info) && isset($info['factor'])
                    && (\is_int($info['factor']) || \is_float($info['factor']))) {
                    $found[$path] = (float)$info['factor'];
                    $count++;
                }
            }
        }
        return $found;
    };
    $writeReport = static function () use (&$written, $report, $marked): void {
        $written['slowdown'] = (object)$marked();
        $json = \json_encode($written, \JSON_UNESCAPED_SLASHES);
        if (!\is_string($json)) {
            throw new \RuntimeException('nanolize benchmark: failed to encode report JSON');
        }
        $tmp = $report . '.tmp';
        if (\file_put_contents($tmp, $json) === false || !\rename($tmp, $report) || !\is_file($report)) {
            throw new \RuntimeException('nanolize benchmark: failed to write report to ' . $report);
        }
    };
    $once = static function (callable $fn, ?callable $setup) use ($wall, $cpu): array {
        $t0 = $wall();
        $hasSetup = $setup !== null;
        $data = $hasSetup ? $setup() : null;
        $built = $wall() - $t0;
        $c0 = $cpu();
        $s0 = $wall();
        if ($hasSetup) {
            $fn($data);
        } else {
            $fn();
        }
        $passed = $wall() - $s0;
        return [$passed, $cpu() - $c0, $built];
    };
    $timed = static function (callable $fn, ?callable $setup, $calls) use (
        $wall, $once, $options, $minCalls, $longSec, $longCalls, $tries, $maxCalls, $defaultWarm, $warmCallsPerSec
    ): array {
        $began = $wall();
        $first = $once($fn, $setup)[0];
        $limit = $options['max_call_seconds'] ?? null;
        if ((\is_int($limit) || \is_float($limit)) && $first > (float)$limit) {
            $again = $once($fn, $setup)[0];
            if ($again > (float)$limit) {
                return ['too_slow' => $again];
            }
        }
        $warm = (isset($options['warm_seconds']) && (\is_int($options['warm_seconds']) || \is_float($options['warm_seconds'])))
            ? (float)$options['warm_seconds'] : $defaultWarm;
        $turns = (int)($warm * $warmCallsPerSec) + 1000;
        while (($wall() - $began) < $warm && $turns > 0) {
            $once($fn, $setup);
            $turns--;
        }
        if ($calls === null) {
            $single = \INF;
            $built = \INF;
            $probe = $first < $longSec ? $tries : 1;
            for ($i = 0; $i < $probe; $i++) {
                $tried = $once($fn, $setup);
                if ($tried[0] < $single) {
                    $single = $tried[0];
                }
                if ($tried[2] < $built) {
                    $built = $tried[2];
                }
            }
            $sample = (isset($options['sample_seconds']) && (\is_int($options['sample_seconds']) || \is_float($options['sample_seconds'])))
                ? (float)$options['sample_seconds'] : 0.2;
            $wanted = (int)\ceil($sample / \max($single + $built, 1e-9));
            $floor = $single < $longSec ? $minCalls : $longCalls;
            $calls = \max($floor, \min($maxCalls, $wanted));
        }
        $seconds = [];
        $processor = [];
        for ($i = 0; $i < (int)$calls; $i++) {
            $time = $once($fn, $setup);
            $seconds[] = $time[0];
            $processor[] = $time[1];
        }
        return [
            'calls' => (int)$calls,
            'seconds' => $seconds,
            'processor_seconds' => $processor,
            'first_seconds' => $first,
        ];
    };

    $writeReport();
    try {
        require_once $benchFile;
    } catch (\Throwable $e) {
        $written['error'] = ['type' => \substr(\get_class($e), 0, 200), 'importing' => true];
        $writeReport();
        throw $e;
    }

    $targetReal = \realpath($benchFile) ?: $benchFile;
    $benches = [];
    $setups = [];
    foreach (\get_defined_functions()['user'] as $fqn) {
        $ref = new \ReflectionFunction($fqn);
        $file = $ref->getFileName();
        if (!\is_string($file) || ((\realpath($file) ?: $file) !== $targetReal)) {
            continue;
        }
        $short = $ref->getShortName();
        if (\strpos($short, $prefix) === 0) {
            $benches[$short] = $fqn;
        } elseif (\stripos($short, $setupPrefix) === 0) {
            $setups[\strtolower($short)] = $fqn;
        }
    }
    \ksort($benches);
    $names = \array_keys($benches);
    if (isset($options['only']) && \is_array($options['only'])) {
        $filtered = [];
        foreach ($options['only'] as $wantedName) {
            if (\is_string($wantedName) && isset($benches[$wantedName]) && !\in_array($wantedName, $filtered, true)) {
                $filtered[] = $wantedName;
            }
        }
        $names = $filtered;
    }

    $written['loaded'] = true;
    $failed = [];
    foreach ($names as $name) {
        $setupName = $setupPrefix . \substr($name, \strlen($prefix));
        $setupFn = $setups[\strtolower($setupName)] ?? null;
        $record = ['name' => $name];
        $raised = null;
        $givenCalls = (isset($given[$name]) && \is_int($given[$name]) && $given[$name] > 0) ? $given[$name] : null;
        $obLevel = \ob_get_level();
        \ob_start(static function () {
            return '';
        });
        try {
            $res = $timed($benches[$name], $setupFn, $givenCalls);
            $record = \array_merge($record, $res);
        } catch (\Throwable $e) {
            $raised = $e;
            $record['error'] = ['type' => \substr(\get_class($e), 0, 200), 'importing' => false];
        } finally {
            while (\ob_get_level() > $obLevel) {
                \ob_end_clean();
            }
        }
        if ($raised !== null) {
            $failed[] = $name;
        }
        $written['cases'][] = $record;
        $writeReport();
    }
    $written['complete'] = true;
    $writeReport();
    if ($failed !== []) {
        throw new \RuntimeException('nanolize benchmark: ' . \implode(', ', $failed) . ' threw');
    }
};

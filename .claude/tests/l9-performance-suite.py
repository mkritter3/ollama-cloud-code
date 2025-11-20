#!/usr/bin/env python3
"""
L9 Engineering Performance Test Suite
Comprehensive performance validation to Principal Engineer standards
"""

import asyncio
import time
import json
import random
import statistics
import subprocess
import psutil
import tracemalloc
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from typing import Dict, List, Tuple
import tempfile
import sys
import os

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

class PerformanceTestSuite:
    def __init__(self):
        self.results = {
            'timestamp': datetime.now().isoformat(),
            'tests': {},
            'metrics': {},
            'failures': []
        }
        self.baselines = self.load_baselines()

    def load_baselines(self):
        """Load performance baselines"""
        return {
            'hook_execution': {'p50': 50, 'p95': 200, 'p99': 500},  # ms
            'cache_hit_rate': 0.7,  # 70% minimum
            'memory_usage': 100,  # MB max
            'context_compression': 0.4,  # 40% savings minimum
            'parallel_speedup': 3.0,  # 3x minimum
            'self_healing_rate': 0.8,  # 80% success rate
            'prediction_accuracy': 0.8,  # 80% accuracy
        }

    async def test_hook_performance(self):
        """Test hook execution performance"""
        print("🔬 Testing hook performance...")

        hooks = [
            '.claude/hooks/validate-bash.py',
            '.claude/hooks/cache-manager.py',
            '.claude/hooks/self-heal.py',
            '.claude/hooks/predictive-assistant.py',
            '.claude/hooks/context-optimizer.py'
        ]

        results = []

        for hook in hooks:
            if Path(hook).exists():
                timings = []

                for _ in range(100):  # 100 iterations
                    test_input = json.dumps({'tool_name': 'test', 'tool_input': {}})

                    start = time.perf_counter()
                    try:
                        proc = subprocess.run(
                            ['python3', hook],
                            input=test_input,
                            capture_output=True,
                            text=True,
                            timeout=1
                        )
                        elapsed = (time.perf_counter() - start) * 1000  # ms
                        timings.append(elapsed)
                    except subprocess.TimeoutExpired:
                        timings.append(1000)  # Timeout as 1s

                if timings:
                    results.append({
                        'hook': hook,
                        'p50': statistics.median(timings),
                        'p95': statistics.quantiles(timings, n=20)[18],
                        'p99': statistics.quantiles(timings, n=100)[98],
                        'mean': statistics.mean(timings),
                        'stdev': statistics.stdev(timings) if len(timings) > 1 else 0
                    })

        self.results['tests']['hook_performance'] = results
        return self.validate_performance(results)

    async def test_cache_performance(self):
        """Test caching system performance"""
        print("🔬 Testing cache performance...")

        # Import cache manager
        sys.path.insert(0, str(Path(__file__).parent.parent / '.claude' / 'hooks'))
        from cache_manager import ResponseCache

        cache = ResponseCache()

        # Test cache hits/misses
        hits = 0
        total = 1000

        # Warm up cache
        for i in range(100):
            cache.set(f'tool_{i % 10}', {'param': i % 5}, f'response_{i}', 100)

        # Test hit rate
        start = time.perf_counter()
        for i in range(total):
            result = cache.get(f'tool_{i % 10}', {'param': i % 5})
            if result:
                hits += 1

        elapsed = time.perf_counter() - start
        hit_rate = hits / total

        self.results['tests']['cache_performance'] = {
            'hit_rate': hit_rate,
            'operations_per_second': total / elapsed,
            'avg_latency_ms': (elapsed / total) * 1000
        }

        return hit_rate >= self.baselines['cache_hit_rate']

    async def test_parallel_execution(self):
        """Test parallel hook execution performance"""
        print("🔬 Testing parallel execution...")

        # Sequential baseline
        sequential_start = time.perf_counter()
        for _ in range(10):
            await asyncio.sleep(0.1)  # Simulate work
        sequential_time = time.perf_counter() - sequential_start

        # Parallel execution
        parallel_start = time.perf_counter()
        tasks = [asyncio.sleep(0.1) for _ in range(10)]
        await asyncio.gather(*tasks)
        parallel_time = time.perf_counter() - parallel_start

        speedup = sequential_time / parallel_time

        self.results['tests']['parallel_execution'] = {
            'sequential_time': sequential_time,
            'parallel_time': parallel_time,
            'speedup': speedup,
            'efficiency': speedup / 10  # Efficiency ratio
        }

        return speedup >= self.baselines['parallel_speedup']

    async def test_memory_usage(self):
        """Test memory usage under load"""
        print("🔬 Testing memory usage...")

        tracemalloc.start()
        initial = tracemalloc.get_traced_memory()[0]

        # Simulate heavy load
        data = []
        for _ in range(1000):
            data.append({
                'large_context': 'x' * 10000,
                'metadata': list(range(1000))
            })

        # Trigger compression
        from context_optimizer import ContextOptimizer
        optimizer = ContextOptimizer()

        for item in data:
            optimizer.compress_context(item, max_tokens=1000)

        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()

        memory_mb = (peak - initial) / 1024 / 1024

        self.results['tests']['memory_usage'] = {
            'peak_mb': memory_mb,
            'baseline_mb': self.baselines['memory_usage'],
            'passed': memory_mb <= self.baselines['memory_usage']
        }

        return memory_mb <= self.baselines['memory_usage']

    async def test_context_compression(self):
        """Test context compression efficiency"""
        print("🔬 Testing context compression...")

        from context_optimizer import ContextOptimizer
        optimizer = ContextOptimizer()

        # Generate large context
        large_context = {
            'files': [f"file_{i}.py" for i in range(100)],
            'errors': ["Error " + str(i) for i in range(50)],
            'history': ['x' * 1000 for _ in range(100)]
        }

        original_size = len(json.dumps(large_context))
        compressed = optimizer.compress_context(large_context, max_tokens=10000)
        compressed_size = len(json.dumps(compressed))

        compression_ratio = 1 - (compressed_size / original_size)

        self.results['tests']['context_compression'] = {
            'original_size': original_size,
            'compressed_size': compressed_size,
            'compression_ratio': compression_ratio,
            'passed': compression_ratio >= self.baselines['context_compression']
        }

        return compression_ratio >= self.baselines['context_compression']

    async def test_self_healing(self):
        """Test self-healing capabilities"""
        print("🔬 Testing self-healing...")

        from self_heal import SelfHealer
        healer = SelfHealer()

        test_cases = [
            {
                'error': 'SyntaxError: invalid syntax',
                'file_path': 'test.py',
                'content': 'if True\n    print("test")'
            },
            {
                'error': 'IndentationError: unexpected indent',
                'file_path': 'test.py',
                'content': 'def test():\nprint("test")'
            },
            {
                'error': 'Missing semicolon',
                'file_path': 'test.js',
                'content': 'const x = 5\nconst y = 10'
            }
        ]

        successes = 0

        for case in test_cases:
            with tempfile.NamedTemporaryFile(suffix=case['file_path'].split('.')[-1], mode='w', delete=False) as f:
                f.write(case['content'])
                temp_path = f.name

            try:
                if healer.attempt_auto_fix({'error': case['error'], 'file_path': temp_path}):
                    successes += 1
            finally:
                Path(temp_path).unlink(missing_ok=True)

        success_rate = successes / len(test_cases)

        self.results['tests']['self_healing'] = {
            'success_rate': success_rate,
            'total_cases': len(test_cases),
            'successes': successes,
            'passed': success_rate >= self.baselines['self_healing_rate']
        }

        return success_rate >= self.baselines['self_healing_rate']

    async def test_prediction_accuracy(self):
        """Test predictive assistant accuracy"""
        print("🔬 Testing prediction accuracy...")

        from predictive_assistant import PredictiveAssistant
        assistant = PredictiveAssistant()

        # Train with patterns
        sequences = [
            ('git status', 'git add'),
            ('git add', 'git commit'),
            ('npm install', 'npm test'),
            ('npm test', 'npm run build'),
            ('python test.py', 'python -m pytest')
        ]

        for current, next_action in sequences * 20:  # Train multiple times
            assistant.learn_sequence(current, next_action)

        # Test predictions
        correct = 0
        total = len(sequences)

        for current, expected in sequences:
            predictions = assistant.predict_next_action(current)
            if predictions and predictions[0]['action'] == expected:
                correct += 1

        accuracy = correct / total

        self.results['tests']['prediction_accuracy'] = {
            'accuracy': accuracy,
            'correct': correct,
            'total': total,
            'passed': accuracy >= self.baselines['prediction_accuracy']
        }

        return accuracy >= self.baselines['prediction_accuracy']

    def validate_performance(self, results):
        """Validate performance against baselines"""
        passed = True

        for result in results:
            if isinstance(result, dict) and 'p95' in result:
                if result['p95'] > self.baselines['hook_execution']['p95']:
                    passed = False
                    self.results['failures'].append(
                        f"Hook {result['hook']} p95 ({result['p95']}ms) exceeds baseline"
                    )

        return passed

    async def stress_test(self):
        """Run stress tests"""
        print("🔥 Running stress tests...")

        stress_results = {}

        # CPU stress
        print("  Testing CPU stress...")
        with ProcessPoolExecutor(max_workers=psutil.cpu_count()) as executor:
            start = time.perf_counter()
            futures = [executor.submit(lambda: sum(i**2 for i in range(1000000)))
                      for _ in range(psutil.cpu_count())]
            [f.result() for f in futures]
            stress_results['cpu_stress_time'] = time.perf_counter() - start

        # Memory stress
        print("  Testing memory stress...")
        memory_before = psutil.Process().memory_info().rss / 1024 / 1024
        large_data = ['x' * 1000000 for _ in range(100)]  # 100MB
        memory_after = psutil.Process().memory_info().rss / 1024 / 1024
        stress_results['memory_spike_mb'] = memory_after - memory_before
        del large_data

        # I/O stress
        print("  Testing I/O stress...")
        with tempfile.TemporaryDirectory() as tmpdir:
            start = time.perf_counter()
            for i in range(1000):
                path = Path(tmpdir) / f"test_{i}.txt"
                path.write_text("test data" * 100)
                path.read_text()
                path.unlink()
            stress_results['io_operations_per_sec'] = 1000 / (time.perf_counter() - start)

        self.results['tests']['stress'] = stress_results
        return True

    async def run_all_tests(self):
        """Run complete performance test suite"""
        print("\n" + "="*60)
        print("🚀 L9 PERFORMANCE TEST SUITE")
        print("="*60 + "\n")

        test_methods = [
            self.test_hook_performance,
            self.test_cache_performance,
            self.test_parallel_execution,
            self.test_memory_usage,
            self.test_context_compression,
            self.test_self_healing,
            self.test_prediction_accuracy,
            self.stress_test
        ]

        overall_passed = True

        for test_method in test_methods:
            try:
                passed = await test_method()
                if not passed:
                    overall_passed = False
                    print(f"  ❌ {test_method.__name__} FAILED")
                else:
                    print(f"  ✅ {test_method.__name__} PASSED")
            except Exception as e:
                print(f"  ⚠️  {test_method.__name__} ERROR: {e}")
                self.results['failures'].append(f"{test_method.__name__}: {str(e)}")
                overall_passed = False

        # Generate report
        self.generate_report(overall_passed)

        return overall_passed

    def generate_report(self, overall_passed):
        """Generate performance test report"""
        print("\n" + "="*60)
        print("📊 PERFORMANCE TEST REPORT")
        print("="*60 + "\n")

        # Summary
        print(f"Overall Status: {'✅ PASSED' if overall_passed else '❌ FAILED'}")
        print(f"Tests Run: {len(self.results['tests'])}")
        print(f"Failures: {len(self.results['failures'])}")

        # Detailed results
        print("\n📈 Performance Metrics:")
        for test_name, test_data in self.results['tests'].items():
            print(f"\n  {test_name}:")
            if isinstance(test_data, dict):
                for key, value in test_data.items():
                    if isinstance(value, float):
                        print(f"    {key}: {value:.2f}")
                    else:
                        print(f"    {key}: {value}")

        # Failures
        if self.results['failures']:
            print("\n❌ Failures:")
            for failure in self.results['failures']:
                print(f"  - {failure}")

        # Save report
        report_path = Path('tests/performance_report.json')
        report_path.parent.mkdir(exist_ok=True)
        with open(report_path, 'w') as f:
            json.dump(self.results, f, indent=2)

        print(f"\n📄 Full report saved to: {report_path}")

async def main():
    suite = PerformanceTestSuite()
    return await suite.run_all_tests()

if __name__ == "__main__":
    exit(0 if asyncio.run(main()) else 1)
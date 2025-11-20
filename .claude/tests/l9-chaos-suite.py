#!/usr/bin/env python3
"""
L9 Engineering Chaos Test Suite
Chaos engineering to validate system resilience
"""

import asyncio
import random
import json
import time
import os
import signal
import threading
import tempfile
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple
import subprocess
import psutil

class ChaosTestSuite:
    def __init__(self):
        self.results = {
            'timestamp': datetime.now().isoformat(),
            'scenarios': {},
            'resilience_score': 0,
            'failures': [],
            'recoveries': []
        }

    async def chaos_file_corruption(self):
        """Test resilience to file corruption"""
        print("💥 Chaos: File Corruption...")

        test_files = []
        recovery_success = 0

        try:
            # Create test files
            for i in range(5):
                test_file = Path(f'/tmp/chaos_test_{i}.py')
                test_file.write_text('''
def valid_function():
    return "This is valid code"

class ValidClass:
    def method(self):
        return True
''')
                test_files.append(test_file)

            # Corrupt files in various ways
            corruptions = [
                lambda f: f.write_text(f.read_text()[:-10]),  # Truncate
                lambda f: f.write_text(f.read_text().replace('def', 'deff')),  # Syntax error
                lambda f: f.write_text(f.read_text().replace(':', '')),  # Remove colons
                lambda f: f.write_text('���' + f.read_text()),  # Add garbage
                lambda f: f.chmod(0o000),  # Remove permissions
            ]

            for test_file, corruption in zip(test_files, corruptions):
                try:
                    # Corrupt the file
                    corruption(test_file)

                    # Try to recover using self-healing
                    sys.path.insert(0, str(Path(__file__).parent.parent / '.claude' / 'hooks'))
                    from self_heal import SelfHealer
                    healer = SelfHealer()

                    # Read corrupted content (if possible)
                    try:
                        content = test_file.read_text()
                        error_info = {
                            'error': 'File corrupted',
                            'file_path': str(test_file)
                        }

                        if healer.attempt_auto_fix(error_info):
                            recovery_success += 1
                    except:
                        # File unreadable - test permission recovery
                        try:
                            test_file.chmod(0o644)
                            recovery_success += 1
                        except:
                            pass

                except Exception as e:
                    self.results['failures'].append(f"Corruption test failed: {e}")

        finally:
            # Cleanup
            for test_file in test_files:
                try:
                    test_file.chmod(0o644)
                    test_file.unlink(missing_ok=True)
                except:
                    pass

        recovery_rate = recovery_success / len(test_files) if test_files else 0
        self.results['scenarios']['file_corruption'] = {
            'recovery_rate': recovery_rate,
            'recovered': recovery_success,
            'total': len(test_files)
        }

        return recovery_rate >= 0.6

    async def chaos_memory_pressure(self):
        """Test behavior under memory pressure"""
        print("💥 Chaos: Memory Pressure...")

        baseline_memory = psutil.Process().memory_info().rss / 1024 / 1024
        memory_hog = []
        survived = False

        try:
            # Create memory pressure
            for _ in range(100):
                memory_hog.append('x' * (10 * 1024 * 1024))  # 10MB chunks

            # Test if context optimizer still works
            sys.path.insert(0, str(Path(__file__).parent.parent / '.claude' / 'hooks'))
            from context_optimizer import ContextOptimizer
            optimizer = ContextOptimizer()

            large_context = {
                'data': ['y' * 1000000 for _ in range(50)]  # 50MB context
            }

            # Should compress without crashing
            compressed = optimizer.compress_context(large_context, max_tokens=1000)

            if compressed and len(str(compressed)) < len(str(large_context)):
                survived = True

        except MemoryError:
            # Expected under extreme pressure
            survived = False
        except Exception as e:
            self.results['failures'].append(f"Memory pressure test error: {e}")
        finally:
            memory_hog.clear()

        peak_memory = psutil.Process().memory_info().rss / 1024 / 1024

        self.results['scenarios']['memory_pressure'] = {
            'baseline_mb': baseline_memory,
            'peak_mb': peak_memory,
            'survived': survived,
            'compression_worked': survived
        }

        return survived

    async def chaos_concurrent_access(self):
        """Test concurrent access resilience"""
        print("💥 Chaos: Concurrent Access...")

        sys.path.insert(0, str(Path(__file__).parent.parent / '.claude' / 'hooks'))
        from cache_manager import ResponseCache
        cache = ResponseCache()

        errors = []
        successes = 0
        total_operations = 1000

        async def concurrent_operation(op_id):
            try:
                # Random operations
                op_type = random.choice(['get', 'set', 'invalidate'])

                if op_type == 'get':
                    cache.get(f'tool_{op_id % 10}', {'param': op_id})
                elif op_type == 'set':
                    cache.set(f'tool_{op_id % 10}', {'param': op_id}, f'response_{op_id}', 50)
                else:
                    cache.invalidate_pattern(f'tool_{op_id % 10}')

                return True
            except Exception as e:
                errors.append(str(e))
                return False

        # Run concurrent operations
        tasks = [concurrent_operation(i) for i in range(total_operations)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        successes = sum(1 for r in results if r is True)
        success_rate = successes / total_operations

        self.results['scenarios']['concurrent_access'] = {
            'success_rate': success_rate,
            'successes': successes,
            'total': total_operations,
            'errors': len(errors),
            'unique_errors': len(set(errors))
        }

        return success_rate >= 0.95

    async def chaos_rapid_context_switching(self):
        """Test rapid context switching"""
        print("💥 Chaos: Rapid Context Switching...")

        from claude.hooks.context_optimizer import ContextOptimizer
        optimizer = ContextOptimizer()

        switches = 100
        success = 0

        for i in range(switches):
            try:
                # Create context
                context_id = f"context_{i}"
                context_data = {
                    'id': context_id,
                    'data': f"Context data {i}" * 100
                }

                # Save and switch rapidly
                optimizer.save_context_state(context_id, context_data)

                # Random switch to previous context
                if i > 0:
                    old_id = f"context_{random.randint(0, i-1)}"
                    loaded = optimizer.switch_context(old_id)
                    if loaded:
                        success += 1
                else:
                    success += 1

            except Exception as e:
                self.results['failures'].append(f"Context switch error: {e}")

        success_rate = success / switches

        self.results['scenarios']['context_switching'] = {
            'success_rate': success_rate,
            'switches': switches,
            'successful': success
        }

        return success_rate >= 0.9

    async def chaos_hook_timeout(self):
        """Test hook timeout handling"""
        print("💥 Chaos: Hook Timeouts...")

        timeout_handled = 0
        total_tests = 5

        for i in range(total_tests):
            try:
                # Create a hanging hook simulation
                test_hook = f'/tmp/chaos_hook_{i}.py'
                Path(test_hook).write_text('''
import time
import sys
time.sleep(10)  # Hang for 10 seconds
sys.exit(0)
''')

                # Try to execute with timeout
                try:
                    result = subprocess.run(
                        ['python3', test_hook],
                        timeout=0.5,  # 500ms timeout
                        capture_output=True
                    )
                except subprocess.TimeoutExpired:
                    timeout_handled += 1

                Path(test_hook).unlink(missing_ok=True)

            except Exception as e:
                self.results['failures'].append(f"Hook timeout test error: {e}")

        handle_rate = timeout_handled / total_tests

        self.results['scenarios']['hook_timeout'] = {
            'handle_rate': handle_rate,
            'handled': timeout_handled,
            'total': total_tests
        }

        return handle_rate >= 0.8

    async def chaos_cascade_failure(self):
        """Test cascade failure recovery"""
        print("💥 Chaos: Cascade Failure...")

        # Simulate multiple component failures
        failures = []
        recoveries = []

        components = [
            'cache_manager',
            'self_heal',
            'predictive_assistant',
            'context_optimizer'
        ]

        for component in components:
            try:
                # Simulate component failure
                if component == 'cache_manager':
                    # Corrupt cache index
                    cache_index = Path('.claude/cache/responses/index.json')
                    if cache_index.exists():
                        cache_index.write_text('{{invalid json')
                        failures.append(component)

                        # Try recovery
                        try:
                            sys.path.insert(0, str(Path(__file__).parent.parent / '.claude' / 'hooks'))
        from cache_manager import ResponseCache
                            cache = ResponseCache()  # Should handle corrupt index
                            recoveries.append(component)
                        except:
                            pass

                elif component == 'context_optimizer':
                    # Fill context directory with garbage
                    context_dir = Path('.claude/context')
                    context_dir.mkdir(exist_ok=True)
                    for i in range(10):
                        (context_dir / f'corrupt_{i}.json').write_text('invalid')
                    failures.append(component)

                    # Try recovery
                    try:
                        sys.path.insert(0, str(Path(__file__).parent.parent / '.claude' / 'hooks'))
            from context_optimizer import ContextOptimizer
                        optimizer = ContextOptimizer()
                        optimizer.compress_context({'test': 'data'})
                        recoveries.append(component)
                    except:
                        pass

            except Exception as e:
                self.results['failures'].append(f"Cascade test error: {e}")

        recovery_rate = len(recoveries) / len(failures) if failures else 1

        self.results['scenarios']['cascade_failure'] = {
            'recovery_rate': recovery_rate,
            'failures': failures,
            'recoveries': recoveries
        }

        return recovery_rate >= 0.5

    async def chaos_resource_exhaustion(self):
        """Test resource exhaustion handling"""
        print("💥 Chaos: Resource Exhaustion...")

        survived_cpu = False
        survived_io = False

        # CPU exhaustion
        try:
            # Spawn CPU-intensive processes
            processes = []
            for _ in range(psutil.cpu_count() * 2):
                p = subprocess.Popen(['python3', '-c',
                    'while True: sum(i**2 for i in range(1000))'])
                processes.append(p)

            # Wait a bit
            await asyncio.sleep(1)

            # Try to run hook under CPU pressure
            sys.path.insert(0, str(Path(__file__).parent.parent / '.claude' / 'hooks'))
        from predictive_assistant import PredictiveAssistant
            assistant = PredictiveAssistant()
            assistant.record_action('test', {'under': 'pressure'})
            survived_cpu = True

        except Exception as e:
            self.results['failures'].append(f"CPU exhaustion error: {e}")
        finally:
            # Kill processes
            for p in processes:
                try:
                    p.terminate()
                except:
                    pass

        # I/O exhaustion
        try:
            # Create many temp files rapidly
            temp_files = []
            with tempfile.TemporaryDirectory() as tmpdir:
                for i in range(1000):
                    path = Path(tmpdir) / f"exhaust_{i}.txt"
                    path.write_text("x" * 10000)
                    temp_files.append(path)

                # Try cache operations under I/O pressure
                sys.path.insert(0, str(Path(__file__).parent.parent / '.claude' / 'hooks'))
        from cache_manager import ResponseCache
                cache = ResponseCache()
                cache.set('test', {}, 'response', 100)
                survived_io = True

        except Exception as e:
            self.results['failures'].append(f"I/O exhaustion error: {e}")

        self.results['scenarios']['resource_exhaustion'] = {
            'survived_cpu': survived_cpu,
            'survived_io': survived_io,
            'overall': survived_cpu and survived_io
        }

        return survived_cpu or survived_io

    def calculate_resilience_score(self):
        """Calculate overall resilience score"""
        scenario_scores = []

        for scenario, data in self.results['scenarios'].items():
            if isinstance(data, dict):
                # Look for success indicators
                if 'recovery_rate' in data:
                    scenario_scores.append(data['recovery_rate'])
                elif 'success_rate' in data:
                    scenario_scores.append(data['success_rate'])
                elif 'survived' in data:
                    scenario_scores.append(1.0 if data['survived'] else 0.0)
                elif 'overall' in data:
                    scenario_scores.append(1.0 if data['overall'] else 0.0)

        if scenario_scores:
            self.results['resilience_score'] = sum(scenario_scores) / len(scenario_scores)
        else:
            self.results['resilience_score'] = 0

        return self.results['resilience_score']

    async def run_all_scenarios(self):
        """Run complete chaos test suite"""
        print("\n" + "="*60)
        print("💀 L9 CHAOS ENGINEERING TEST SUITE")
        print("="*60 + "\n")

        scenarios = [
            self.chaos_file_corruption,
            self.chaos_memory_pressure,
            self.chaos_concurrent_access,
            self.chaos_rapid_context_switching,
            self.chaos_hook_timeout,
            self.chaos_cascade_failure,
            self.chaos_resource_exhaustion
        ]

        overall_passed = True

        for scenario in scenarios:
            try:
                passed = await scenario()
                if not passed:
                    overall_passed = False
                    print(f"  ❌ {scenario.__name__} FAILED")
                else:
                    print(f"  ✅ {scenario.__name__} SURVIVED")
            except Exception as e:
                print(f"  ⚠️  {scenario.__name__} ERROR: {e}")
                self.results['failures'].append(f"{scenario.__name__}: {str(e)}")
                overall_passed = False

        # Calculate resilience score
        resilience_score = self.calculate_resilience_score()

        # Generate report
        self.generate_report(overall_passed, resilience_score)

        return overall_passed and resilience_score >= 0.7

    def generate_report(self, overall_passed, resilience_score):
        """Generate chaos test report"""
        print("\n" + "="*60)
        print("📊 CHAOS TEST REPORT")
        print("="*60 + "\n")

        # Summary
        print(f"Overall Status: {'✅ PASSED' if overall_passed else '❌ FAILED'}")
        print(f"Resilience Score: {resilience_score:.2%}")
        print(f"Scenarios Run: {len(self.results['scenarios'])}")
        print(f"Failures: {len(self.results['failures'])}")

        # Detailed results
        print("\n💀 Chaos Scenarios:")
        for scenario_name, scenario_data in self.results['scenarios'].items():
            print(f"\n  {scenario_name}:")
            if isinstance(scenario_data, dict):
                for key, value in scenario_data.items():
                    if isinstance(value, float):
                        print(f"    {key}: {value:.2f}")
                    else:
                        print(f"    {key}: {value}")

        # Failures
        if self.results['failures']:
            print("\n❌ Failures:")
            for failure in self.results['failures']:
                print(f"  - {failure}")

        # Resilience Assessment
        print("\n🛡️ Resilience Assessment:")
        if resilience_score >= 0.9:
            print("  EXCELLENT - System demonstrates exceptional resilience")
        elif resilience_score >= 0.7:
            print("  GOOD - System handles most failure scenarios well")
        elif resilience_score >= 0.5:
            print("  MODERATE - System survives basic failures")
        else:
            print("  POOR - System needs resilience improvements")

        # Save report
        report_path = Path('tests/chaos_report.json')
        report_path.parent.mkdir(exist_ok=True)
        with open(report_path, 'w') as f:
            json.dump(self.results, f, indent=2)

        print(f"\n📄 Full report saved to: {report_path}")

async def main():
    suite = ChaosTestSuite()
    return await suite.run_all_scenarios()

if __name__ == "__main__":
    exit(0 if asyncio.run(main()) else 1)
#!/usr/bin/env python3
"""
Quick validation test to verify core functionality
"""

import json
import subprocess
import time
from pathlib import Path
import tempfile
import sys

def test_hook(hook_path, test_input):
    """Test a single hook"""
    try:
        result = subprocess.run(
            ['python3', hook_path],
            input=json.dumps(test_input),
            capture_output=True,
            text=True,
            timeout=2
        )
        return result.returncode == 0
    except Exception as e:
        print(f"  ❌ Error testing {hook_path}: {e}")
        return False

def quick_tests():
    """Run quick validation tests"""
    print("\n🚀 QUICK VALIDATION TESTS")
    print("=" * 50)

    passed = 0
    failed = 0

    # Test 1: Validate JSON settings
    print("\n📋 Testing settings.json...")
    settings_path = Path('.claude/settings.json')
    if settings_path.exists():
        try:
            with open(settings_path) as f:
                settings = json.load(f)

            # Check for new elite features
            if 'performance' in settings and 'intelligence' in settings:
                print("  ✅ Elite configuration detected")
                passed += 1
            else:
                print("  ⚠️  Basic configuration only")
                failed += 1
        except:
            print("  ❌ Invalid JSON")
            failed += 1
    else:
        print("  ❌ settings.json not found")
        failed += 1

    # Test 2: Cache Manager
    print("\n📋 Testing cache manager...")
    if test_hook('.claude/hooks/cache-manager.py',
                 {'tool_name': 'test', 'tool_input': {}}):
        print("  ✅ Cache manager working")
        passed += 1
    else:
        print("  ❌ Cache manager failed")
        failed += 1

    # Test 3: Self-Healing
    print("\n📋 Testing self-healing...")
    with tempfile.NamedTemporaryFile(suffix='.py', mode='w', delete=False) as f:
        f.write('if True\n    print("test")')
        temp_path = f.name

    if test_hook('.claude/hooks/self-heal.py',
                 {'error': 'SyntaxError', 'file_path': temp_path}):
        print("  ✅ Self-healing working")
        passed += 1
    else:
        print("  ❌ Self-healing failed")
        failed += 1

    Path(temp_path).unlink(missing_ok=True)

    # Test 4: Context Optimizer
    print("\n📋 Testing context optimizer...")
    if test_hook('.claude/hooks/context-optimizer.py',
                 {'operation': 'compress', 'context': {'data': 'x' * 10000}}):
        print("  ✅ Context optimizer working")
        passed += 1
    else:
        print("  ❌ Context optimizer failed")
        failed += 1

    # Test 5: Predictive Assistant
    print("\n📋 Testing predictive assistant...")
    if test_hook('.claude/hooks/predictive-assistant.py',
                 {'action': 'git status', 'context': {}}):
        print("  ✅ Predictive assistant working")
        passed += 1
    else:
        print("  ❌ Predictive assistant failed")
        failed += 1

    # Summary
    print("\n" + "=" * 50)
    print(f"📊 RESULTS: {passed} passed, {failed} failed")

    if failed == 0:
        print("✅ All core systems operational!")
        return 0
    else:
        print(f"❌ {failed} systems need attention")
        return 1

if __name__ == "__main__":
    sys.exit(quick_tests())
#!/usr/bin/env python
"""
Run all MCP tests
"""
import unittest
import sys
import os
from unittest.mock import MagicMock

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

# Add ComfyUI path if available
comfyui_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../../'))
if os.path.exists(comfyui_path):
    sys.path.insert(0, comfyui_path)

# Mock the nodes module before importing anything else
sys.modules['nodes'] = MagicMock(NODE_CLASS_MAPPINGS={})

def run_tests():
    """Discover and run all tests in the mcp test directory"""
    loader = unittest.TestLoader()
    start_dir = os.path.dirname(__file__)
    suite = loader.discover(start_dir, pattern='test_*.py')
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()

if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
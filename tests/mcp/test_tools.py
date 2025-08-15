import unittest
import asyncio
import json
from unittest.mock import MagicMock, patch

import sys
import os

# Add paths for testing
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))
# Add ComfyUI path if available
comfyui_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../../'))
if os.path.exists(comfyui_path):
    sys.path.insert(0, comfyui_path)

# Mock the nodes module before importing
sys.modules['nodes'] = MagicMock(NODE_CLASS_MAPPINGS={})

from src.mcp.workflow import WorkflowManager
from src.mcp.tools import MCPTools
from src.defn import NodeDefn, NodeParam, NodeOutput


class TestMCPTools(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.workflow_manager = WorkflowManager()
        self.tools = MCPTools(self.workflow_manager)
        
        # Mock node definitions
        self.mock_node_defs = {
            "LoadImage": NodeDefn(
                name="LoadImage",
                class_name="LoadImage",
                input_types=[
                    NodeParam(name="image", type="STRING", required=True, desc={})
                ],
                output_types=[
                    NodeOutput(name="IMAGE", type="IMAGE"),
                    NodeOutput(name="MASK", type="MASK")
                ],
                category=["image"]
            ),
            "SaveImage": NodeDefn(
                name="SaveImage",
                class_name="SaveImage",
                input_types=[
                    NodeParam(name="images", type="IMAGE", required=True, desc={}),
                    NodeParam(name="filename_prefix", type="STRING", required=False, desc={})
                ],
                output_types=[],
                category=["image"]
            )
        }
        
        # Patch collect_defns
        patcher = patch('src.mcp.tools.collect_defns')
        self.mock_collect_defns = patcher.start()
        self.mock_collect_defns.return_value = self.mock_node_defs
        self.addCleanup(patcher.stop)
    
    def tearDown(self):
        self.loop.close()
    
    def test_open(self):
        result = self.loop.run_until_complete(self.tools.open())
        
        self.assertEqual(result["status"], "ok")
        self.assertIn("workflow_id", result["content"])
        self.assertIsNotNone(result["content"]["workflow_id"])
    
    def test_dump_empty_workflow(self):
        # Create workflow
        create_result = self.loop.run_until_complete(self.tools.open())
        workflow_id = create_result["content"]["workflow_id"]
        
        # Dump it
        result = self.loop.run_until_complete(
            self.tools.dump(workflow_id)
        )
        
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["content"]["workflow_json"], "{}")
    
    def test_dump_nonexistent_workflow(self):
        result = self.loop.run_until_complete(
            self.tools.dump("nonexistent-id")
        )
        
        self.assertEqual(result["status"], "error")
        self.assertIn("not found", result["content"])
    
    def test_add_node(self):
        # Create workflow
        create_result = self.loop.run_until_complete(self.tools.open())
        workflow_id = create_result["content"]["workflow_id"]
        
        # Add node
        result = self.loop.run_until_complete(
            self.tools.add(workflow_id, "LoadImage", {"image": "test.png"})
        )
        
        self.assertEqual(result["status"], "ok")
        self.assertIn("node_id", result["content"])
        self.assertIsNotNone(result["content"]["node_id"])
    
    def test_add_unknown_node_class(self):
        # Create workflow
        create_result = self.loop.run_until_complete(self.tools.open())
        workflow_id = create_result["content"]["workflow_id"]
        
        # Add unknown node
        result = self.loop.run_until_complete(
            self.tools.add(workflow_id, "UnknownNode", {})
        )
        
        self.assertEqual(result["status"], "error")
        self.assertIn("Unknown node class", result["content"])
    
    def test_remove_node(self):
        # Create workflow and add node
        create_result = self.loop.run_until_complete(self.tools.open())
        workflow_id = create_result["content"]["workflow_id"]
        
        add_result = self.loop.run_until_complete(
            self.tools.add(workflow_id, "LoadImage", {"image": "test.png"})
        )
        node_id = add_result["content"]["node_id"]
        
        # Remove node
        result = self.loop.run_until_complete(
            self.tools.remove(workflow_id, node_id)
        )
        
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["content"], {})
    
    def test_remove_nonexistent_node(self):
        # Create workflow
        create_result = self.loop.run_until_complete(self.tools.open())
        workflow_id = create_result["content"]["workflow_id"]
        
        # Remove nonexistent node
        result = self.loop.run_until_complete(
            self.tools.remove(workflow_id, "nonexistent-node")
        )
        
        self.assertEqual(result["status"], "error")
    
    def test_node_info(self):
        # Create workflow and add node
        create_result = self.loop.run_until_complete(self.tools.open())
        workflow_id = create_result["content"]["workflow_id"]
        
        add_result = self.loop.run_until_complete(
            self.tools.add(workflow_id, "LoadImage", {"image": "test.png"})
        )
        node_id = add_result["content"]["node_id"]
        
        # Get node info
        result = self.loop.run_until_complete(
            self.tools.node_info(workflow_id, node_id)
        )
        
        self.assertEqual(result["status"], "ok")
        content = result["content"]
        self.assertEqual(content["node_id"], node_id)
        self.assertEqual(content["class_type"], "LoadImage")
        self.assertEqual(content["parameters"], {"image": "test.png"})
        self.assertEqual(len(content["inputs"]), 1)
        self.assertEqual(len(content["outputs"]), 2)
    
    def test_connect(self):
        # Create workflow and add nodes
        create_result = self.loop.run_until_complete(self.tools.open())
        workflow_id = create_result["content"]["workflow_id"]
        
        load_result = self.loop.run_until_complete(
            self.tools.add(workflow_id, "LoadImage", {"image": "test.png"})
        )
        load_id = load_result["content"]["node_id"]
        
        save_result = self.loop.run_until_complete(
            self.tools.add(workflow_id, "SaveImage", {"filename_prefix": "output"})
        )
        save_id = save_result["content"]["node_id"]
        
        # Connect nodes
        result = self.loop.run_until_complete(
            self.tools.connect(workflow_id, load_id, 0, save_id, 0)
        )
        
        self.assertEqual(result["status"], "ok")
        self.assertTrue(result["content"]["success"])
    
    def test_connect_nonexistent_nodes(self):
        # Create workflow
        create_result = self.loop.run_until_complete(self.tools.open())
        workflow_id = create_result["content"]["workflow_id"]
        
        # Try to connect nonexistent nodes
        result = self.loop.run_until_complete(
            self.tools.connect(workflow_id, "node1", 0, "node2", 0)
        )
        
        self.assertEqual(result["status"], "error")
    
    def test_validate_valid_workflow(self):
        # Create workflow with properly connected nodes
        create_result = self.loop.run_until_complete(self.tools.open())
        workflow_id = create_result["content"]["workflow_id"]
        
        # Add nodes with all required inputs provided as parameters
        load_result = self.loop.run_until_complete(
            self.tools.add(workflow_id, "LoadImage", {"image": "test.png"})
        )
        
        # Validate
        result = self.loop.run_until_complete(
            self.tools.validate(workflow_id)
        )
        
        self.assertEqual(result["status"], "ok")
        self.assertTrue(result["content"]["valid"])
        self.assertEqual(len(result["content"]["errors"]), 0)
    
    def test_validate_missing_required_input(self):
        # Create workflow with missing required input
        create_result = self.loop.run_until_complete(self.tools.open())
        workflow_id = create_result["content"]["workflow_id"]
        
        # Add SaveImage without required "images" input
        save_result = self.loop.run_until_complete(
            self.tools.add(workflow_id, "SaveImage", {"filename_prefix": "output"})
        )
        
        # Validate
        result = self.loop.run_until_complete(
            self.tools.validate(workflow_id)
        )
        
        self.assertEqual(result["status"], "ok")
        self.assertFalse(result["content"]["valid"])
        self.assertGreater(len(result["content"]["errors"]), 0)
        self.assertIn("Required input", result["content"]["errors"][0]["message"])
    
    def test_get_node_types_resource(self):
        resource = self.tools.get_node_types_resource()
        
        self.assertIn("# ComfyUI Node Types", resource)
        self.assertIn("## Category: image", resource)
        self.assertIn("### LoadImage", resource)
        self.assertIn("### SaveImage", resource)
        self.assertIn("**Inputs:**", resource)
        self.assertIn("**Outputs:**", resource)
    
    def test_workflow_complete_flow(self):
        # Test complete workflow: create, add nodes, connect, validate, dump
        
        # 1. Create workflow
        create_result = self.loop.run_until_complete(self.tools.open())
        workflow_id = create_result["content"]["workflow_id"]
        
        # 2. Add nodes
        load_result = self.loop.run_until_complete(
            self.tools.add(workflow_id, "LoadImage", {"image": "input.png"})
        )
        load_id = load_result["content"]["node_id"]
        
        save_result = self.loop.run_until_complete(
            self.tools.add(workflow_id, "SaveImage", {"filename_prefix": "output"})
        )
        save_id = save_result["content"]["node_id"]
        
        # 3. Connect nodes
        connect_result = self.loop.run_until_complete(
            self.tools.connect(workflow_id, load_id, 0, save_id, 0)
        )
        self.assertTrue(connect_result["content"]["success"])
        
        # 4. Validate
        validate_result = self.loop.run_until_complete(
            self.tools.validate(workflow_id)
        )
        self.assertTrue(validate_result["content"]["valid"])
        
        # 5. Dump
        dump_result = self.loop.run_until_complete(
            self.tools.dump(workflow_id)
        )
        workflow_json = json.loads(dump_result["content"]["workflow_json"])
        
        self.assertEqual(len(workflow_json), 2)
        self.assertIn("1", workflow_json)
        self.assertIn("2", workflow_json)
        self.assertEqual(workflow_json["1"]["class_type"], "LoadImage")
        self.assertEqual(workflow_json["2"]["class_type"], "SaveImage")


if __name__ == '__main__':
    unittest.main()
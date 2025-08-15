import unittest
import asyncio
from datetime import datetime, timedelta

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

from src.mcp.workflow import (
    NodeConnection, WorkflowNode, Workflow, WorkflowManager
)


class TestWorkflowNode(unittest.TestCase):
    def test_workflow_node_creation(self):
        node = WorkflowNode(
            node_id="test-id",
            class_type="TestNode",
            parameters={"param1": 10, "param2": "value"}
        )
        self.assertEqual(node.node_id, "test-id")
        self.assertEqual(node.class_type, "TestNode")
        self.assertEqual(node.parameters, {"param1": 10, "param2": "value"})
        self.assertEqual(len(node.inputs), 0)
    
    def test_workflow_node_to_api_format(self):
        node = WorkflowNode(
            node_id="test-id",
            class_type="TestNode",
            parameters={"param1": 10}
        )
        node.inputs[0] = ("source-id", 1)
        
        api_format = node.to_api_format(1)
        self.assertEqual(api_format["class_type"], "TestNode")
        self.assertEqual(api_format["inputs"]["param1"], 10)
        self.assertIn("_meta", api_format)
        self.assertEqual(api_format["_meta"]["connections"]["0"], ["source-id", 1])


class TestWorkflow(unittest.TestCase):
    def test_workflow_creation(self):
        workflow = Workflow(workflow_id="test-workflow")
        self.assertEqual(workflow.workflow_id, "test-workflow")
        self.assertEqual(len(workflow.nodes), 0)
        self.assertEqual(len(workflow.connections), 0)
    
    def test_add_node(self):
        workflow = Workflow(workflow_id="test-workflow")
        node_id = workflow.add_node("LoadImage", {"image": "test.png"})
        
        self.assertIsNotNone(node_id)
        self.assertEqual(len(workflow.nodes), 1)
        self.assertEqual(workflow.nodes[node_id].class_type, "LoadImage")
        self.assertEqual(workflow.nodes[node_id].parameters, {"image": "test.png"})
    
    def test_remove_node(self):
        workflow = Workflow(workflow_id="test-workflow")
        node_id = workflow.add_node("LoadImage", {})
        
        workflow.remove_node(node_id)
        self.assertEqual(len(workflow.nodes), 0)
    
    def test_remove_nonexistent_node(self):
        workflow = Workflow(workflow_id="test-workflow")
        with self.assertRaises(ValueError):
            workflow.remove_node("nonexistent-id")
    
    def test_connect_nodes(self):
        workflow = Workflow(workflow_id="test-workflow")
        source_id = workflow.add_node("LoadImage", {})
        target_id = workflow.add_node("SaveImage", {})
        
        workflow.connect_nodes(source_id, 0, target_id, 0)
        
        self.assertEqual(len(workflow.connections), 1)
        conn = workflow.connections[0]
        self.assertEqual(conn.source_node_id, source_id)
        self.assertEqual(conn.source_output_index, 0)
        self.assertEqual(conn.target_node_id, target_id)
        self.assertEqual(conn.target_input_index, 0)
        
        target_node = workflow.nodes[target_id]
        self.assertEqual(target_node.inputs[0], (source_id, 0))
    
    def test_connect_nonexistent_nodes(self):
        workflow = Workflow(workflow_id="test-workflow")
        with self.assertRaises(ValueError):
            workflow.connect_nodes("source", 0, "target", 0)
    
    def test_remove_node_with_connections(self):
        workflow = Workflow(workflow_id="test-workflow")
        node1 = workflow.add_node("Node1", {})
        node2 = workflow.add_node("Node2", {})
        node3 = workflow.add_node("Node3", {})
        
        workflow.connect_nodes(node1, 0, node2, 0)
        workflow.connect_nodes(node2, 0, node3, 0)
        
        workflow.remove_node(node2)
        
        self.assertEqual(len(workflow.nodes), 2)
        self.assertEqual(len(workflow.connections), 0)
        self.assertEqual(len(workflow.nodes[node3].inputs), 0)
    
    def test_to_api_format_empty(self):
        workflow = Workflow(workflow_id="test-workflow")
        api_format = workflow.to_api_format()
        self.assertEqual(api_format, {})
    
    def test_to_api_format_with_nodes(self):
        workflow = Workflow(workflow_id="test-workflow")
        node1 = workflow.add_node("LoadImage", {"image": "test.png"})
        node2 = workflow.add_node("SaveImage", {"filename": "output"})
        workflow.connect_nodes(node1, 0, node2, 0)
        
        api_format = workflow.to_api_format()
        
        self.assertEqual(len(api_format), 2)
        self.assertIn("1", api_format)
        self.assertIn("2", api_format)
        self.assertEqual(api_format["1"]["class_type"], "LoadImage")
        self.assertEqual(api_format["2"]["class_type"], "SaveImage")


class TestWorkflowManager(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.manager = WorkflowManager(max_workflows=3, ttl_hours=1)
    
    def tearDown(self):
        self.loop.close()
    
    def test_create_workflow(self):
        workflow_id = self.loop.run_until_complete(
            self.manager.create_workflow()
        )
        self.assertIsNotNone(workflow_id)
        self.assertEqual(len(self.manager.workflows), 1)
    
    def test_get_workflow(self):
        workflow_id = self.loop.run_until_complete(
            self.manager.create_workflow()
        )
        workflow = self.loop.run_until_complete(
            self.manager.get_workflow(workflow_id)
        )
        self.assertIsNotNone(workflow)
        self.assertEqual(workflow.workflow_id, workflow_id)
    
    def test_get_nonexistent_workflow(self):
        workflow = self.loop.run_until_complete(
            self.manager.get_workflow("nonexistent")
        )
        self.assertIsNone(workflow)
    
    def test_delete_workflow(self):
        workflow_id = self.loop.run_until_complete(
            self.manager.create_workflow()
        )
        success = self.loop.run_until_complete(
            self.manager.delete_workflow(workflow_id)
        )
        self.assertTrue(success)
        self.assertEqual(len(self.manager.workflows), 0)
    
    def test_delete_nonexistent_workflow(self):
        success = self.loop.run_until_complete(
            self.manager.delete_workflow("nonexistent")
        )
        self.assertFalse(success)
    
    def test_max_workflows_limit(self):
        # Create max workflows
        ids = []
        for _ in range(3):
            workflow_id = self.loop.run_until_complete(
                self.manager.create_workflow()
            )
            ids.append(workflow_id)
        
        self.assertEqual(len(self.manager.workflows), 3)
        
        # Create one more - should evict the oldest
        new_id = self.loop.run_until_complete(
            self.manager.create_workflow()
        )
        
        self.assertEqual(len(self.manager.workflows), 3)
        self.assertNotIn(ids[0], self.manager.workflows)
        self.assertIn(new_id, self.manager.workflows)
    
    def test_ttl_cleanup(self):
        # Create workflow with expired timestamp
        workflow_id = self.loop.run_until_complete(
            self.manager.create_workflow()
        )
        
        # Manually set last_accessed to expired time
        workflow = self.manager.workflows[workflow_id]
        workflow.last_accessed = datetime.now() - timedelta(hours=2)
        
        # Create new workflow should trigger cleanup
        new_id = self.loop.run_until_complete(
            self.manager.create_workflow()
        )
        
        self.assertNotIn(workflow_id, self.manager.workflows)
        self.assertIn(new_id, self.manager.workflows)
    
    def test_lru_ordering(self):
        # Create 3 workflows
        id1 = self.loop.run_until_complete(self.manager.create_workflow())
        id2 = self.loop.run_until_complete(self.manager.create_workflow())
        id3 = self.loop.run_until_complete(self.manager.create_workflow())
        
        # Access id1 (moves to end)
        self.loop.run_until_complete(self.manager.get_workflow(id1))
        
        # Create new workflow - should evict id2 (least recently used)
        id4 = self.loop.run_until_complete(self.manager.create_workflow())
        
        self.assertIn(id1, self.manager.workflows)
        self.assertNotIn(id2, self.manager.workflows)
        self.assertIn(id3, self.manager.workflows)
        self.assertIn(id4, self.manager.workflows)


if __name__ == '__main__':
    unittest.main()
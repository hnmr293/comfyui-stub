import uuid
import json
import asyncio
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import OrderedDict

from ..defn import NodeDefn, get_defn
from ..make_json import create_node_types_for_api


@dataclass
class NodeConnection:
    source_node_defn: NodeDefn
    source_node_id: str
    source_output_index: int
    target_node_defn: NodeDefn
    target_node_id: str
    target_input_index: int


@dataclass
class WorkflowNode:
    node_id: str
    node_defn: NodeDefn
    class_type: str
    parameters: Dict[str, Any]
    inputs: Dict[int, Tuple[str, int]] = field(
        default_factory=dict
    )  # input_index -> (source_node_id, source_output_index)


@dataclass
class Workflow:
    workflow_id: str
    nodes: Dict[str, WorkflowNode] = field(default_factory=dict)
    connections: List[NodeConnection] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    last_accessed: datetime = field(default_factory=datetime.now)

    def add_node(self, class_type: str, parameters: Dict[str, Any]) -> tuple[str, NodeDefn]:
        """Add a new node to the workflow"""
        node_id = str(uuid.uuid4())
        defn = get_defn(class_type)
        if not defn:
            raise ValueError(f"Node class {class_type} not found in definitions")
        input_keys = [x.name for x in defn.input_types]
        for key, val in parameters.items():
            if key not in input_keys:
                msg = (
                    f"Parameter {key} is not defined for node class {class_type}\n"
                    + "node definition:\n"
                    + json.dumps(create_node_types_for_api([defn]), indent=2)
                )
                raise ValueError(msg)
        node = WorkflowNode(node_id, defn, class_type, parameters)
        self.nodes[node_id] = node
        self.last_accessed = datetime.now()
        return node_id, defn

    def remove_node(self, node_id: str) -> None:
        """Remove a node and its connections"""
        if node_id not in self.nodes:
            raise ValueError(f"Node {node_id} not found in workflow")

        # Remove all connections involving this node
        self.connections = [
            conn for conn in self.connections if conn.source_node_id != node_id and conn.target_node_id != node_id
        ]

        # Remove from other nodes' inputs
        for node in self.nodes.values():
            node.inputs = {idx: conn for idx, conn in node.inputs.items() if conn[0] != node_id}

        # Remove the node itself
        del self.nodes[node_id]
        self.last_accessed = datetime.now()

    def connect_nodes(
        self, source_node_id: str, source_output_index: int, target_node_id: str, target_input_index: int
    ) -> None:
        """Connect two nodes"""
        if source_node_id not in self.nodes:
            raise ValueError(f"Source node {source_node_id} not found")
        if target_node_id not in self.nodes:
            raise ValueError(f"Target node {target_node_id} not found")

        source_node = self.nodes[source_node_id]
        source_node_defn = source_node.node_defn

        target_node = self.nodes[target_node_id]
        target_node_defn = target_node.node_defn

        # Validate output index
        if source_output_index >= len(source_node_defn.output_types):
            msg = (
                f"Invalid output index {source_output_index} for node {source_node_id} (max: {len(source_node_defn.output_types) - 1})\n"
                + "node definition:\n"
                + json.dumps(create_node_types_for_api([source_node_defn]), indent=2)
            )
            raise ValueError(msg)

        # Validate input index
        if target_input_index >= len(target_node_defn.input_types):
            msg = (
                f"Invalid input index {target_input_index} for node {target_node_id} (max: {len(target_node_defn.input_types) - 1})\n"
                + "node definition:\n"
                + json.dumps(create_node_types_for_api([target_node_defn]), indent=2)
            )
            raise ValueError(msg)

        # Validate type
        source_type = source_node_defn.output_types[source_output_index].type
        target_type = target_node_defn.input_types[target_input_index].type
        if source_type != target_type:
            msg = (
                f"Type mismatch: source output type {source_type} does not match target input type {target_type}\n"
                + "node definitions:\n"
                + json.dumps(create_node_types_for_api([source_node_defn, target_node_defn]), indent=2)
            )
            raise ValueError(msg)

        # Remove any existing connection to this input
        if target_input_index in target_node.inputs:
            # Remove old connection from connections list
            old_source_id, old_output_idx = target_node.inputs[target_input_index]
            self.connections = [
                conn
                for conn in self.connections
                if not (conn.target_node_id == target_node_id and conn.target_input_index == target_input_index)
            ]

        # Add new connection
        connection = NodeConnection(
            source_node_defn=source_node_defn,
            source_node_id=source_node_id,
            source_output_index=source_output_index,
            target_node_defn=target_node_defn,
            target_node_id=target_node_id,
            target_input_index=target_input_index,
        )
        self.connections.append(connection)
        target_node.inputs[target_input_index] = (source_node_id, source_output_index)
        self.last_accessed = datetime.now()

    def to_api_format(self) -> Dict[str, Any]:
        """Convert workflow to ComfyUI API format"""
        if not self.nodes:
            return {}

        # Create a mapping from node_id to index
        node_id_to_index = {node_id: str(idx) for idx, node_id in enumerate(self.nodes.keys(), 1)}
        api_workflow = {}

        # 1. Add nodes
        for node_id, node in self.nodes.items():
            node_index = node_id_to_index[node_id]
            api_workflow[node_index] = {
                "class_type": node.class_type,
                "_meta": {
                    "title": node.class_type,
                },
            }

        # 2. Add connections
        for conn in self.connections:
            source_node_index = node_id_to_index[conn.source_node_id]
            target_node_index = node_id_to_index[conn.target_node_id]

            # Ensure the connection is in the API format
            if source_node_index not in api_workflow:
                raise ValueError(f"Source node {conn.source_node_id} not found in API workflow")
            if target_node_index not in api_workflow:
                raise ValueError(f"Target node {conn.target_node_id} not found in API workflow")

            # Add connection to target node's inputs
            target_node = api_workflow[target_node_index]
            if "inputs" not in target_node:
                target_node["inputs"] = {}
            input_type = conn.target_node_defn.input_types[conn.target_input_index]
            target_node["inputs"][input_type.name] = [
                source_node_index,
                conn.source_output_index,
            ]

        # 3. Add parameters
        for node_id, node in self.nodes.items():
            node_index = node_id_to_index[node_id]
            if node_index not in api_workflow:
                raise ValueError(f"Node {node_id} not found in API workflow")
            if "inputs" not in api_workflow[node_index]:
                api_workflow[node_index]["inputs"] = {}
            for param_name, param_value in node.parameters.items():
                if param_name in api_workflow[node_index]["inputs"]:
                    raise ValueError(f"Parameter {param_name} already exists for node {node_id}")
                api_workflow[node_index]["inputs"][param_name] = param_value

        return api_workflow


class WorkflowManager:
    def __init__(self, max_workflows: int = 100, ttl_hours: int = 1):
        self.workflows: OrderedDict[str, Workflow] = OrderedDict()
        self.max_workflows = max_workflows
        self.ttl = timedelta(hours=ttl_hours)
        self.lock = asyncio.Lock()

    async def create_workflow(self) -> str:
        """Create a new workflow"""
        async with self.lock:
            workflow_id = str(uuid.uuid4())
            workflow = Workflow(workflow_id=workflow_id)

            # Cleanup old workflows if needed
            await self._cleanup_workflows()

            # Check capacity
            if len(self.workflows) >= self.max_workflows:
                # Remove least recently used
                self.workflows.popitem(last=False)

            self.workflows[workflow_id] = workflow
            return workflow_id

    async def get_workflow(self, workflow_id: str) -> Optional[Workflow]:
        """Get a workflow by ID"""
        async with self.lock:
            workflow = self.workflows.get(workflow_id)
            if workflow:
                workflow.last_accessed = datetime.now()
                # Move to end (most recently used)
                self.workflows.move_to_end(workflow_id)
            return workflow

    async def delete_workflow(self, workflow_id: str) -> bool:
        """Delete a workflow"""
        async with self.lock:
            if workflow_id in self.workflows:
                del self.workflows[workflow_id]
                return True
            return False

    async def _cleanup_workflows(self) -> None:
        """Remove workflows that haven't been accessed recently"""
        now = datetime.now()
        expired_ids = []

        for workflow_id, workflow in self.workflows.items():
            if now - workflow.last_accessed > self.ttl:
                expired_ids.append(workflow_id)

        for workflow_id in expired_ids:
            del self.workflows[workflow_id]

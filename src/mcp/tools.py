import json
import logging
import traceback
from typing import Dict, Any, List, Optional
from dataclasses import asdict

from ..defn import collect_defns, NodeDefn, NodeParam, NodeOutput
from ..make_json import create_node_types_for_api
from .workflow import WorkflowManager, Workflow

logger = logging.getLogger(__name__)


class MCPTools:
    def __init__(self, workflow_manager: WorkflowManager):
        self.workflow_manager = workflow_manager
        self._node_definitions: Optional[Dict[str, NodeDefn]] = None

    @property
    def node_definitions(self) -> Dict[str, NodeDefn]:
        """Lazy load node definitions"""
        if self._node_definitions is None:
            self._node_definitions = collect_defns()
        return self._node_definitions

    async def open(self) -> Dict[str, Any]:
        """Create a new workflow"""
        try:
            workflow_id = await self.workflow_manager.create_workflow()
            return {"status": "ok", "content": {"workflow_id": workflow_id}}
        except Exception as e:
            logger.error(f"Error in open: {e}\n{traceback.format_exc()}")
            return {"status": "error", "content": str(e)}

    async def dump(self, workflow_id: str) -> Dict[str, Any]:
        """Export workflow as JSON"""
        try:
            workflow = await self.workflow_manager.get_workflow(workflow_id)
            if not workflow:
                return {"status": "error", "content": f"Workflow {workflow_id} not found"}

            api_format = workflow.to_api_format()
            workflow_json = json.dumps(api_format, separators=(",", ":"))

            return {"status": "ok", "content": {"workflow_json": workflow_json}}
        except Exception as e:
            logger.error(f"Error in dump: {e}\n{traceback.format_exc()}")
            return {"status": "error", "content": str(e)}

    async def add(self, workflow_id: str, node_class: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Add a node to workflow"""
        try:
            workflow = await self.workflow_manager.get_workflow(workflow_id)
            if not workflow:
                return {"status": "error", "content": f"Workflow {workflow_id} not found"}

            # Validate node class exists
            if node_class not in self.node_definitions:
                # Find similar node names
                import difflib

                all_node_names = list(self.node_definitions.keys())
                suggestions = difflib.get_close_matches(node_class, all_node_names, n=5, cutoff=0.4)

                error_info = {
                    "message": f"Unknown node class: {node_class}",
                    "requested_node": node_class,
                    "suggestions": suggestions if suggestions else [],
                    "available_nodes": len(all_node_names),
                }
                return {"status": "error", "content": error_info}

            node_id, node_defn = workflow.add_node(node_class, parameters)

            ref = create_node_types_for_api([node_defn])
            return {"status": "ok", "content": {"node_id": node_id, "node": json.dumps(ref, indent=2)}}
        except Exception as e:
            logger.error(f"Error in add: {e}\n{traceback.format_exc()}")
            return {"status": "error", "content": str(e)}

    async def remove(self, workflow_id: str, node_id: str) -> Dict[str, Any]:
        """Remove a node from workflow"""
        try:
            workflow = await self.workflow_manager.get_workflow(workflow_id)
            if not workflow:
                return {"status": "error", "content": f"Workflow {workflow_id} not found"}

            workflow.remove_node(node_id)

            return {"status": "ok", "content": {}}
        except Exception as e:
            logger.error(f"Error in remove: {e}\n{traceback.format_exc()}")
            return {"status": "error", "content": str(e)}

    async def node_info(self, workflow_id: str, node_id: str) -> Dict[str, Any]:
        """Get node information"""
        try:
            workflow = await self.workflow_manager.get_workflow(workflow_id)
            if not workflow:
                return {"status": "error", "content": f"Workflow {workflow_id} not found"}

            if node_id not in workflow.nodes:
                return {"status": "error", "content": f"Node {node_id} not found in workflow"}

            node = workflow.nodes[node_id]
            node_defn = self.node_definitions.get(node.class_type)

            if not node_defn:
                return {"status": "error", "content": f"Node definition not found for {node.class_type}"}

            # Build inputs info
            inputs_info = []
            for idx, param in enumerate(node_defn.input_types):
                input_info = {
                    "index": idx,
                    "name": param.name,
                    "type": param.type if isinstance(param.type, str) else "COMBO",
                    "connected": idx in node.inputs,
                }
                inputs_info.append(input_info)

            # Build outputs info
            outputs_info = []
            for idx, output in enumerate(node_defn.output_types):
                output_info = {
                    "index": idx,
                    "name": output.name or output.type,
                    "type": output.type,
                    "connected": any(
                        conn.source_node_id == node_id and conn.source_output_index == idx
                        for conn in workflow.connections
                    ),
                }
                outputs_info.append(output_info)

            return {
                "status": "ok",
                "content": {
                    "node_id": node_id,
                    "class_type": node.class_type,
                    "parameters": node.parameters,
                    "inputs": inputs_info,
                    "outputs": outputs_info,
                },
            }
        except Exception as e:
            logger.error(f"Error in node_info: {e}\n{traceback.format_exc()}")
            return {"status": "error", "content": str(e)}

    async def connect(
        self,
        workflow_id: str,
        source_node_id: str,
        source_output_index: int,
        target_node_id: str,
        target_input_index: int,
    ) -> Dict[str, Any]:
        """Connect two nodes"""
        try:
            workflow = await self.workflow_manager.get_workflow(workflow_id)
            if not workflow:
                return {"status": "error", "content": f"Workflow {workflow_id} not found"}

            # Get node information for better error messages
            source_node = workflow.nodes.get(source_node_id)
            target_node = workflow.nodes.get(target_node_id)

            if not source_node:
                return {"status": "error", "content": f"Source node {source_node_id} not found in workflow"}
            if not target_node:
                return {"status": "error", "content": f"Target node {target_node_id} not found in workflow"}

            # Get node definitions for detailed info
            source_defn = self.node_definitions.get(source_node.class_type)
            target_defn = self.node_definitions.get(target_node.class_type)

            try:
                workflow.connect_nodes(source_node_id, source_output_index, target_node_id, target_input_index)
                return {"status": "ok", "content": {}}
            except ValueError as ve:
                # Enhanced error information
                error_info = {
                    "message": str(ve),
                    "source_node": {
                        "id": source_node_id,
                        "class": source_node.class_type,
                        "outputs": (
                            [
                                {"index": i, "name": out.name or out.type, "type": out.type}
                                for i, out in enumerate(source_defn.output_types)
                            ]
                            if source_defn
                            else []
                        ),
                    },
                    "target_node": {
                        "id": target_node_id,
                        "class": target_node.class_type,
                        "inputs": (
                            [
                                {"index": i, "name": inp.name, "type": inp.type, "required": inp.required}
                                for i, inp in enumerate(target_defn.input_types)
                            ]
                            if target_defn
                            else []
                        ),
                    },
                    "attempted_connection": {
                        "source_output_index": source_output_index,
                        "target_input_index": target_input_index,
                    },
                }
                return {"status": "error", "content": error_info}

        except Exception as e:
            logger.error(f"Error in connect: {e}\n{traceback.format_exc()}")
            return {"status": "error", "content": str(e)}

    async def validate(self, workflow_id: str) -> Dict[str, Any]:
        """Validate workflow"""
        try:
            workflow = await self.workflow_manager.get_workflow(workflow_id)
            if not workflow:
                return {"status": "error", "content": f"Workflow {workflow_id} not found"}

            errors = []
            warnings = []

            # Validate each node
            for node_id, node in workflow.nodes.items():
                node_defn = self.node_definitions.get(node.class_type)
                if not node_defn:
                    errors.append({"node_id": node_id, "message": f"Unknown node class: {node.class_type}"})
                    continue

                # Check required inputs
                for idx, param in enumerate(node_defn.input_types):
                    if param.required and idx not in node.inputs:
                        # Check if parameter is provided directly
                        if param.name not in node.parameters:
                            errors.append(
                                {"node_id": node_id, "message": f"Required input '{param.name}' is not connected"}
                            )

            # TODO: Add more validation rules
            # - Type compatibility checks
            # - Cycle detection
            # - Output usage warnings

            valid = len(errors) == 0

            return {"status": "ok", "content": {"valid": valid, "errors": errors, "warnings": warnings}}
        except Exception as e:
            logger.error(f"Error in validate: {e}\n{traceback.format_exc()}")
            return {"status": "error", "content": str(e)}

    def get_node_types_resource(self) -> str:
        """Generate node types documentation in Markdown format"""
        lines = ["# ComfyUI Node Types\n"]

        # Group nodes by category
        nodes_by_category: Dict[str, List[NodeDefn]] = {}
        for node_name, node_defn in self.node_definitions.items():
            category = "/".join(node_defn.category) if node_defn.category else "uncategorized"
            if category not in nodes_by_category:
                nodes_by_category[category] = []
            nodes_by_category[category].append(node_defn)

        # Sort categories
        for category in sorted(nodes_by_category.keys()):
            lines.append(f"\n## Category: {category}\n")

            # Sort nodes in category
            nodes = sorted(nodes_by_category[category], key=lambda n: n.name)

            for node in nodes:
                lines.append(f"\n### {node.name}")

                # Add description if available
                lines.append(f"Class: {node.class_name}\n")

                # Inputs
                if node.input_types:
                    lines.append("**Inputs:**")
                    for idx, param in enumerate(node.input_types):
                        param_type = param.type
                        if isinstance(param_type, list):
                            param_type = f"COMBO[{','.join(map(str, param_type))}]"

                        required = " (required)" if param.required else " (optional)"
                        lines.append(f"- {idx}: {param.name} ({param_type}){required}")
                else:
                    lines.append("**Inputs:** None")

                # Outputs
                lines.append("\n**Outputs:**")
                if node.output_types:
                    for idx, output in enumerate(node.output_types):
                        output_name = output.name or output.type
                        lines.append(f"- {idx}: {output_name} ({output.type})")
                else:
                    lines.append("- None")

                lines.append("")

        return "\n".join(lines)

    async def search_node(self, query: str, limit: int = 100) -> Dict[str, Any]:
        """Search for nodes by name"""

        query = query.strip().lower()
        if not query:
            return {"status": "error", "content": "Query cannot be empty"}

        found = []
        for node_name, node_defn in self.node_definitions.items():
            if query in node_name.lower() or query in node_defn.name.lower():
                found.append(node_defn)

        results = create_node_types_for_api(found)
        return {"status": "ok", "content": {"result": results}}

#!/usr/bin/env python3
"""Source-only typed surface-closure IR contract candidate.

This module is deliberately independent of ArtifactCore, Qt, Diligent, and
shader-language source. It normalizes value-expression programs plus weighted
surface closures into a deterministic, serializable material program.
"""

from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import math
import re
import struct
from pathlib import Path
from typing import Any


SCHEMA_ID = "artifact.shadergraph.surface-ir"
SCHEMA_VERSION = 5
IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")
MAX_VALUE_OPERATIONS = 16384
MAX_SURFACE_NODES = 4096
MAX_RAMP_STOPS = 32
ASSET_UUID = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")

VALUE_TYPES = {"Float", "Vector2", "Vector3", "Vector4"}
CONTEXT_TYPES = VALUE_TYPES | {"TangentFrame"}
VECTOR_LANES = {"Vector2": 2, "Vector3": 3, "Vector4": 4}
PARAMETER_TYPES = {"Float32", "Vector3F32", "Vector4F32", "RampStops"}
RESOURCE_FIELDS = {
    "resourceKey", "resourceId", "nodeId", "resourceKind",
    "samplerContract", "uvContract", "sampleContract",
    "colorInterpretation", "samplerKey",
}
RESOURCE_ADAPTER_FIELDS = {"slot", "shaderSymbol", "samplerSymbol"}

PRINCIPLED_INPUTS = {
    "baseColor": "Vector4",
    "metallic": "Float",
    "roughness": "Float",
    "specular": "Float",
    "ior": "Float",
    "transmission": "Float",
    "thinWall": "Float",
    "coat": "Float",
    "coatRoughness": "Float",
    "coatIor": "Float",
    "coatTint": "Vector4",
    "coatNormalStrength": "Float",
    "sheen": "Float",
    "sheenRoughness": "Float",
    "sheenTint": "Vector4",
    "subsurface": "Float",
    "subsurfaceColor": "Vector4",
    "subsurfaceRadius": "Vector3",
    "subsurfaceRoughness": "Float",
    "subsurfaceIor": "Float",
    "subsurfaceAnisotropy": "Float",
    "specularTint": "Vector4",
    "thinFilmThickness": "Float",
    "thinFilmIor": "Float",
    "anisotropy": "Float",
    "anisotropyRotation": "Float",
    "emissionColor": "Vector4",
    "emissionStrength": "Float",
    "alpha": "Float",
    "normal": "Vector3",
    "occlusion": "Float",
}
CLOSURE_INPUTS = {
    "principled": PRINCIPLED_INPUTS,
    "diffuse": {"color": "Vector4", "roughness": "Float", "normal": "Vector3"},
    "glossy": {
        "color": "Vector4", "roughness": "Float", "anisotropy": "Float",
        "rotation": "Float", "normal": "Vector3",
    },
    "glass": {
        "color": "Vector4", "roughness": "Float", "ior": "Float",
        "normal": "Vector3",
    },
    "emission": {"color": "Vector4", "strength": "Float"},
}
SOURCE_CONTEXT_REQUIREMENTS = {
    "artifact.input.texcoord.uv0.x": {
        "contextId": "artifact.material.surface.uv0",
        "component": "x",
        "valueType": "Float",
    },
    "artifact.input.texcoord.uv0.vector2": {
        "contextId": "artifact.material.surface.uv0",
        "component": "xy",
        "valueType": "Vector2",
    },
    "artifact.normal.map.tangent_to_world": {
        "contextId": "artifact.material.surface.tangent_frame",
        "component": "worldFromTangent",
        "valueType": "TangentFrame",
    },
}
TANGENT_TO_WORLD_NORMAL_OPERATION = "artifact.normal.map.tangent_to_world"
FIXED_TEXTURE_RESOURCE_KEYS = {
    "artifact.texture.sample.base_color": "base_color",
    "artifact.texture.sample.opacity": "opacity",
    "artifact.texture.sample.emission": "emission",
    "artifact.texture.sample.metallic_roughness": "metallic_roughness",
    "artifact.texture.sample.normal": "normal",
    "artifact.texture.sample.occlusion": "occlusion",
}
GENERIC_TEXTURE_OPERATION = "artifact.texture.sample.image2d"
TEXTURE_RESOURCE_CONTRACTS = {
    "resourceKind": "sampledTexture2D",
    "samplerContract": "legacy-shared-sampler-uncharacterized",
    "uvContract": "explicit-Vector2-input-no-implicit-transform",
    "sampleContract": "raw-float4-no-implicit-swizzle-or-color-decode",
}
GENERIC_TEXTURE_RESOURCE_CONTRACTS = {
    "resourceKind": "sampledTexture2D",
    "samplerContract": "resolved-per-node-binding",
    "uvContract": "explicit-Vector2-input-no-implicit-transform",
    "sampleContract": "raw-float4-no-implicit-swizzle-or-color-decode",
}
NORMAL_COORDINATE_SPACES = {"Tangent", "World"}
NORMALIZATION_POLICIES = {"normalizeAtClosure"}


class SurfaceIRDiagnostic(ValueError):
    def __init__(self, code: str, path: str, message: str):
        super().__init__(message)
        self.code = code
        self.path = path

    def to_json(self) -> dict[str, str]:
        return {"code": self.code, "path": self.path, "message": str(self)}


def _fail(code: str, path: str, message: str) -> None:
    raise SurfaceIRDiagnostic(code, path, message)


def _pointer(value: str) -> str:
    return value.replace("~", "~0").replace("/", "~1")


def _identifier(value: Any, path: str, code: str) -> str:
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        _fail(code, path, "identifier is invalid")
    return value


def _f32(value: Any, path: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail("surface.ir.value.invalid", path, "value must be a number")
    try:
        number = float(value)
    except OverflowError:
        _fail("surface.ir.value.invalid", path, "value exceeds binary32 range")
    if not math.isfinite(number):
        _fail("surface.ir.value.invalid", path, "value must be finite")
    try:
        result = struct.unpack("<f", struct.pack("<f", number))[0]
    except OverflowError:
        _fail("surface.ir.value.invalid", path, "value exceeds binary32 range")
    if not math.isfinite(result):
        _fail("surface.ir.value.invalid", path, "value exceeds binary32 range")
    return 0.0 if result == 0.0 else result


def _typed_value(value_type: Any, value: Any, path: str) -> tuple[str, Any]:
    if not isinstance(value_type, str) or value_type not in VALUE_TYPES:
        _fail("surface.ir.type.unsupported", path + "/valueType", "value type is unsupported")
    if value_type == "Float":
        return value_type, _f32(value, path)
    lanes = VECTOR_LANES[value_type]
    if not isinstance(value, list) or len(value) != lanes:
        _fail("surface.ir.value.arity", path, f"{value_type} requires {lanes} lanes")
    return value_type, [_f32(component, f"{path}/{index}")
                        for index, component in enumerate(value)]


def _normalize_value_semantic(raw: Any, path: str) -> dict[str, str]:
    if (not isinstance(raw, dict) or
            set(raw) != {"semanticType", "coordinateSpace", "normalization"} or
            raw.get("semanticType") != "Normal" or
            not isinstance(raw.get("coordinateSpace"), str) or
            raw.get("coordinateSpace") not in NORMAL_COORDINATE_SPACES or
            not isinstance(raw.get("normalization"), str) or
            raw.get("normalization") not in NORMALIZATION_POLICIES):
        _fail("surface.ir.semantic.invalid", path,
              "value semantic must declare a supported Normal space and normalization policy")
    return {"semanticType": "Normal",
            "coordinateSpace": raw["coordinateSpace"],
            "normalization": raw["normalization"]}


def _parameter_value(value_type: Any, value: Any, path: str) -> tuple[str, Any]:
    if value_type == "Float32":
        return value_type, _f32(value, path)
    if value_type == "Vector3F32":
        _, result = _typed_value("Vector3", value, path)
        return value_type, result
    if value_type == "Vector4F32":
        _, result = _typed_value("Vector4", value, path)
        return value_type, result
    if value_type == "RampStops":
        if not isinstance(value, list) or not 2 <= len(value) <= MAX_RAMP_STOPS:
            _fail("surface.ir.parameter.invalid", path, "RampStops count is outside the prototype bound")
        stops = []
        for index, stop in enumerate(value):
            stop_path = f"{path}/{index}"
            if not isinstance(stop, dict) or set(stop) != {"position", "color"}:
                _fail("surface.ir.parameter.invalid", stop_path, "RampStops record has an invalid shape")
            _, color = _typed_value("Vector4", stop["color"], stop_path + "/color")
            stops.append({"position": _f32(stop["position"], stop_path + "/position"),
                          "color": color})
        return value_type, stops
    _fail("surface.ir.parameter.type.unsupported", path + "/valueType",
          "parameter type is unsupported")


def output_operand(typed_ir: Any) -> dict[str, Any]:
    """Return a typed producer operand for a value prototype's selected output."""
    path = "/typedIR/output"
    if (not isinstance(typed_ir, dict) or
            set(typed_ir) != {"schemaId", "schemaVersion", "output", "operations",
                              "graphParameters"} or
            typed_ir.get("schemaId") != "artifact.shadergraph.typed-ir" or
            isinstance(typed_ir.get("schemaVersion"), bool) or
            not isinstance(typed_ir.get("schemaVersion"), int) or
            typed_ir.get("schemaVersion") != 1 or
            not isinstance(typed_ir.get("operations"), list) or
            not isinstance(typed_ir.get("graphParameters"), list) or
            not isinstance(typed_ir.get("output"), dict) or
            set(typed_ir["output"]) != {"nodeId", "socketId", "valueType"}):
        _fail("surface.ir.value_program.invalid", "/typedIR",
              "value program is not a supported typed-IR record")
    output = typed_ir["output"]
    value_type = output.get("valueType")
    if not isinstance(value_type, str) or value_type not in VALUE_TYPES:
        _fail("surface.ir.type.unsupported", path + "/valueType",
              "value program output type is unsupported")
    return {
        "valueType": value_type,
        "producer": {
            "nodeId": _identifier(output.get("nodeId"), path + "/nodeId",
                                   "surface.ir.reference.invalid"),
            "socketId": _identifier(output.get("socketId"), path + "/socketId",
                                     "surface.ir.reference.invalid"),
        },
    }


def _normalize_operand(raw: Any, expected_type: str, path: str) -> tuple[dict[str, Any], set[tuple[str, str]]]:
    if (not isinstance(raw, dict) or set(raw) != {"valueType", "producer"} and
            set(raw) != {"valueType", "defaultValue"}):
        _fail("surface.ir.operand.invalid", path, "operand must contain one typed producer or default")
    value_type = raw.get("valueType")
    if value_type != expected_type:
        _fail("surface.ir.type.mismatch", path + "/valueType",
              f"expected {expected_type}, received {value_type}")
    if "producer" in raw:
        producer = raw["producer"]
        if (not isinstance(producer, dict) or set(producer) != {"nodeId", "socketId"}):
            _fail("surface.ir.reference.invalid", path + "/producer",
                  "producer reference must contain nodeId and socketId")
        reference = {
            "nodeId": _identifier(producer.get("nodeId"), path + "/producer/nodeId",
                                   "surface.ir.reference.invalid"),
            "socketId": _identifier(producer.get("socketId"), path + "/producer/socketId",
                                    "surface.ir.reference.invalid"),
        }
        return {"valueType": value_type, "producer": reference}, {
            (reference["nodeId"], reference["socketId"])}
    _, default_value = _typed_value(value_type, raw["defaultValue"], path + "/defaultValue")
    return {"valueType": value_type, "defaultValue": default_value}, set()


def _normalize_resource_dependency(raw: Any, path: str) -> dict[str, Any]:
    if not isinstance(raw, dict):
        _fail("surface.ir.resource.invalid", path, "resource dependency must be an object")
    unknown = set(raw) - RESOURCE_FIELDS - RESOURCE_ADAPTER_FIELDS
    if unknown:
        key = sorted(unknown)[0]
        _fail("surface.ir.resource.field.unsupported", path + "/" + _pointer(key),
              f"resource dependency field {key} is not in the semantic contract")
    if not {"resourceKey", "resourceKind"} <= set(raw):
        _fail("surface.ir.resource.invalid", path,
              "resource dependency requires resourceKey and resourceKind")
    result: dict[str, Any] = {
        "resourceKey": _identifier(raw["resourceKey"], path + "/resourceKey",
                                    "surface.ir.resource.invalid"),
        "resourceKind": _identifier(raw["resourceKind"], path + "/resourceKind",
                                     "surface.ir.resource.invalid"),
    }
    for key in ("resourceId", "nodeId", "samplerKey"):
        if key in raw:
            result[key] = _identifier(raw[key], path + "/" + key,
                                      "surface.ir.resource.invalid")
    for key in ("samplerContract", "uvContract", "sampleContract", "colorInterpretation"):
        if key in raw:
            if not isinstance(raw[key], str) or not raw[key]:
                _fail("surface.ir.resource.invalid", path + "/" + key,
                      "resource contract must be a non-empty string")
            result[key] = raw[key]
    return result


def _normalize_operation(raw: Any, path: str) -> tuple[dict[str, Any], set[tuple[str, str]]]:
    if not isinstance(raw, dict):
        _fail("surface.ir.operation.invalid", path, "value operation must be an object")
    required = {"nodeId", "operationId", "semanticVersion", "implementationId",
                "inputs", "outputs", "parameters"}
    allowed = required | {"resourceDependencies", "sourceContext", "outputSemantics",
                         "registryContractSha256"}
    if not required <= set(raw) or set(raw) - allowed:
        _fail("surface.ir.operation.shape.invalid", path,
              "value operation has missing or unsupported fields")
    node_id = _identifier(raw["nodeId"], path + "/nodeId", "surface.ir.operation.invalid")
    for key in ("operationId", "implementationId"):
        _identifier(raw[key], path + "/" + key, "surface.ir.operation.invalid")
    version = raw["semanticVersion"]
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        _fail("surface.ir.operation.version.invalid", path + "/semanticVersion",
              "semantic version must be a positive integer")

    raw_inputs = raw["inputs"]
    raw_outputs = raw["outputs"]
    raw_parameters = raw["parameters"]
    if not all(isinstance(items, list) for items in (raw_inputs, raw_outputs, raw_parameters)):
        _fail("surface.ir.operation.collection.invalid", path,
              "operation inputs, outputs, and parameters must be arrays")
    inputs = []
    input_ids: set[str] = set()
    roots: set[tuple[str, str]] = set()
    for index, item in enumerate(raw_inputs):
        item_path = f"{path}/inputs/{index}"
        keys = {"socketId", "valueType", "required", "defaultValue", "producer"}
        if not isinstance(item, dict) or set(item) != keys:
            _fail("surface.ir.operation.input.invalid", item_path,
                  "value input has an invalid shape")
        socket_id = _identifier(item["socketId"], item_path + "/socketId",
                                "surface.ir.operation.input.invalid")
        if socket_id in input_ids:
            _fail("surface.ir.operation.input.duplicate", item_path + "/socketId",
                  "value input socket is duplicated")
        input_ids.add(socket_id)
        value_type = item["valueType"]
        if (not isinstance(value_type, str) or value_type not in VALUE_TYPES or
                not isinstance(item["required"], bool)):
            _fail("surface.ir.operation.input.invalid", item_path,
                  "value input type or required flag is invalid")
        producer = item["producer"]
        default_value = item["defaultValue"]
        normalized_input = {"socketId": socket_id, "valueType": value_type,
                            "required": item["required"], "defaultValue": None,
                            "producer": None}
        if producer is not None:
            if (not isinstance(producer, dict) or
                    set(producer) != {"nodeId", "socketId"} or default_value is not None):
                _fail("surface.ir.operation.input.invalid", item_path,
                      "linked input must have one producer and no default")
            producer_ref = {
                "nodeId": _identifier(producer["nodeId"], item_path + "/producer/nodeId",
                                       "surface.ir.reference.invalid"),
                "socketId": _identifier(producer["socketId"], item_path + "/producer/socketId",
                                         "surface.ir.reference.invalid"),
            }
            normalized_input["producer"] = producer_ref
            roots.add((producer_ref["nodeId"], producer_ref["socketId"]))
        elif default_value is None or item["required"]:
            _fail("surface.ir.operation.input.missing", item_path,
                  "value input has no valid source")
        else:
            _, normalized_input["defaultValue"] = _typed_value(
                value_type, default_value, item_path + "/defaultValue")
        inputs.append(normalized_input)

    outputs = []
    output_ids: set[str] = set()
    for index, item in enumerate(raw_outputs):
        item_path = f"{path}/outputs/{index}"
        if not isinstance(item, dict) or set(item) != {"socketId", "valueType"}:
            _fail("surface.ir.operation.output.invalid", item_path,
                  "value output has an invalid shape")
        socket_id = _identifier(item["socketId"], item_path + "/socketId",
                                "surface.ir.operation.output.invalid")
        if (socket_id in output_ids or not isinstance(item["valueType"], str) or
                item["valueType"] not in VALUE_TYPES):
            _fail("surface.ir.operation.output.invalid", item_path,
                  "value output socket or type is invalid")
        output_ids.add(socket_id)
        outputs.append({"socketId": socket_id, "valueType": item["valueType"]})
    if not outputs:
        _fail("surface.ir.operation.output.missing", path + "/outputs",
              "value operation must provide at least one typed output")

    output_semantics = []
    if "outputSemantics" in raw:
        raw_semantics = raw["outputSemantics"]
        if not isinstance(raw_semantics, list):
            _fail("surface.ir.semantic.invalid", path + "/outputSemantics",
                  "output semantics must be an array")
        semantics_by_socket = {item["socketId"]: item["valueType"]
                               for item in outputs}
        semantic_socket_ids: set[str] = set()
        for index, item in enumerate(raw_semantics):
            semantic_path = f"{path}/outputSemantics/{index}"
            if not isinstance(item, dict) or set(item) != {"socketId", "semantic"}:
                _fail("surface.ir.semantic.invalid", semantic_path,
                      "output semantic has an invalid shape")
            socket_id = _identifier(item["socketId"], semantic_path + "/socketId",
                                    "surface.ir.semantic.invalid")
            if (socket_id in semantic_socket_ids or
                    semantics_by_socket.get(socket_id) != "Vector3"):
                _fail("surface.ir.semantic.type.invalid", semantic_path + "/socketId",
                      "Normal semantics require a unique Vector3 output")
            semantic_socket_ids.add(socket_id)
            output_semantics.append({
                "socketId": socket_id,
                "semantic": _normalize_value_semantic(
                    item["semantic"], semantic_path + "/semantic"),
            })
        output_semantics.sort(key=lambda item: item["socketId"])

    parameters = []
    parameter_ids: set[str] = set()
    for index, item in enumerate(raw_parameters):
        item_path = f"{path}/parameters/{index}"
        keys = {"parameterId", "valueType", "value", "graphParameterId"}
        if not isinstance(item, dict) or set(item) != keys:
            _fail("surface.ir.operation.parameter.invalid", item_path,
                  "value parameter has an invalid shape")
        parameter_id = _identifier(item["parameterId"], item_path + "/parameterId",
                                    "surface.ir.operation.parameter.invalid")
        if parameter_id in parameter_ids:
            _fail("surface.ir.operation.parameter.duplicate", item_path + "/parameterId",
                  "value parameter is duplicated")
        parameter_ids.add(parameter_id)
        value_type = item["valueType"]
        if not isinstance(value_type, str) or value_type not in PARAMETER_TYPES:
            _fail("surface.ir.parameter.type.unsupported", item_path + "/valueType",
                  "value parameter type is unsupported")
        graph_parameter_id = item["graphParameterId"]
        if graph_parameter_id is not None:
            graph_parameter_id = _identifier(graph_parameter_id,
                                             item_path + "/graphParameterId",
                                             "surface.ir.parameter.reference.invalid")
            if item["value"] is not None:
                _fail("surface.ir.parameter.invalid", item_path,
                      "shared parameter must not duplicate its literal value")
            value = None
        else:
            if item["value"] is None:
                _fail("surface.ir.parameter.missing", item_path + "/value",
                      "unshared parameter requires a value")
            _, value = _parameter_value(value_type, item["value"], item_path + "/value")
        parameters.append({"parameterId": parameter_id, "valueType": value_type,
                           "value": value, "graphParameterId": graph_parameter_id})

    result: dict[str, Any] = {
        "nodeId": node_id,
        "operationId": raw["operationId"],
        "semanticVersion": version,
        "implementationId": raw["implementationId"],
        "inputs": sorted(inputs, key=lambda item: item["socketId"]),
        "outputs": sorted(outputs, key=lambda item: item["socketId"]),
        "parameters": sorted(parameters, key=lambda item: item["parameterId"]),
    }
    if "outputSemantics" in raw:
        result["outputSemantics"] = output_semantics
    if "registryContractSha256" in raw:
        contract_hash = raw["registryContractSha256"]
        if not isinstance(contract_hash, str) or not re.fullmatch(r"[0-9A-Fa-f]{64}",
                                                                  contract_hash):
            _fail("surface.ir.registry.contract_hash.invalid",
                  path + "/registryContractSha256",
                  "registry contract hash must be a 64-character hexadecimal string")
        result["registryContractSha256"] = contract_hash.upper()
    if "resourceDependencies" in raw:
        dependencies = raw["resourceDependencies"]
        if not isinstance(dependencies, list):
            _fail("surface.ir.resource.invalid", path + "/resourceDependencies",
                  "resource dependencies must be an array")
        normalized_dependencies = [
            _normalize_resource_dependency(item,
                                          f"{path}/resourceDependencies/{index}")
            for index, item in enumerate(dependencies)
        ]
        keys = [(item["resourceKey"], item.get("resourceId", ""))
                for item in normalized_dependencies]
        if len(set(keys)) != len(keys):
            _fail("surface.ir.resource.duplicate", path + "/resourceDependencies",
                  "resource dependency is duplicated")
        result["resourceDependencies"] = sorted(
            normalized_dependencies,
            key=lambda item: (item["resourceKey"], item.get("resourceId", "")))
    if "sourceContext" in raw:
        context = raw["sourceContext"]
        if (not isinstance(context, dict) or
                set(context) != {"contextId", "component", "valueType"} or
                not isinstance(context["valueType"], str) or
                context["valueType"] not in CONTEXT_TYPES):
            _fail("surface.ir.context.invalid", path + "/sourceContext",
                  "source context must contain a typed identity")
        result["sourceContext"] = {
            "contextId": _identifier(context["contextId"],
                                     path + "/sourceContext/contextId",
                                     "surface.ir.context.invalid"),
            "component": _identifier(context["component"],
                                     path + "/sourceContext/component",
                                     "surface.ir.context.invalid"),
            "valueType": context["valueType"],
        }
    return result, roots


def _load_operation_contracts(raw: Any) -> dict[tuple[str, int], dict[str, Any]]:
    path = "/operationRegistry"
    if (not isinstance(raw, dict) or set(raw) != {"schemaVersion", "kind", "operations"} or
            isinstance(raw.get("schemaVersion"), bool) or
            not isinstance(raw.get("schemaVersion"), int) or
            raw.get("schemaVersion") != 1 or
            raw.get("kind") != "artifact-shader-graph-rd-operation-registry" or
            not isinstance(raw.get("operations"), list)):
        _fail("surface.ir.registry.invalid", path,
              "operation registry has an unsupported schema or shape")
    if len(raw["operations"]) > MAX_VALUE_OPERATIONS:
        _fail("surface.ir.limit.exceeded", path + "/operations",
              "operation registry exceeds the prototype bound")
    if not raw["operations"]:
        _fail("surface.ir.registry.operation.missing", path + "/operations",
              "operation registry must contain at least one operation")

    contracts: dict[tuple[str, int], dict[str, Any]] = {}
    for index, item in enumerate(raw["operations"]):
        item_path = f"{path}/operations/{index}"
        required_fields = {"operationId", "semanticVersion", "displayName", "category",
                           "implementationId", "inputs", "outputs", "parameters"}
        if not isinstance(item, dict) or set(item) != required_fields:
            _fail("surface.ir.registry.operation.invalid", item_path,
                  "registered operation has an unsupported shape")
        operation_id = _identifier(item["operationId"], item_path + "/operationId",
                                    "surface.ir.registry.operation.invalid")
        version = item["semanticVersion"]
        if isinstance(version, bool) or not isinstance(version, int) or version < 1:
            _fail("surface.ir.registry.operation.invalid", item_path + "/semanticVersion",
                  "registered semantic version must be a positive integer")
        implementation_id = _identifier(
            item["implementationId"], item_path + "/implementationId",
            "surface.ir.registry.operation.invalid")
        for field in ("displayName", "category"):
            if not isinstance(item[field], str) or not item[field]:
                _fail("surface.ir.registry.operation.invalid", item_path + "/" + field,
                      "registered presentation fields must be non-empty strings")
        if not all(isinstance(item[field], list) for field in
                   ("inputs", "outputs", "parameters")):
            _fail("surface.ir.registry.operation.invalid", item_path,
                  "registered operation signatures must be arrays")

        inputs = []
        input_ids: set[str] = set()
        for input_index, socket in enumerate(item["inputs"]):
            socket_path = f"{item_path}/inputs/{input_index}"
            if (not isinstance(socket, dict) or
                    not {"socketId", "valueType", "required"} <= set(socket) or
                    set(socket) - {"socketId", "valueType", "required", "default"}):
                _fail("surface.ir.registry.input.invalid", socket_path,
                      "registered input has an unsupported shape")
            socket_id = _identifier(socket["socketId"], socket_path + "/socketId",
                                    "surface.ir.registry.input.invalid")
            value_type = socket["valueType"]
            if (socket_id in input_ids or not isinstance(value_type, str) or
                    value_type not in VALUE_TYPES or
                    not isinstance(socket["required"], bool)):
                _fail("surface.ir.registry.input.invalid", socket_path,
                      "registered input identity, type, or required flag is invalid")
            input_ids.add(socket_id)
            normalized_socket = {"socketId": socket_id, "valueType": value_type,
                                 "required": socket["required"]}
            if "default" in socket:
                _, normalized_socket["defaultValue"] = _typed_value(
                    value_type, socket["default"], socket_path + "/default")
            inputs.append(normalized_socket)

        outputs = []
        output_ids: set[str] = set()
        for output_index, socket in enumerate(item["outputs"]):
            socket_path = f"{item_path}/outputs/{output_index}"
            if not isinstance(socket, dict) or set(socket) != {"socketId", "valueType"}:
                _fail("surface.ir.registry.output.invalid", socket_path,
                      "registered output has an unsupported shape")
            socket_id = _identifier(socket["socketId"], socket_path + "/socketId",
                                    "surface.ir.registry.output.invalid")
            value_type = socket["valueType"]
            if (socket_id in output_ids or not isinstance(value_type, str) or
                    value_type not in VALUE_TYPES):
                _fail("surface.ir.registry.output.invalid", socket_path,
                      "registered output identity or type is invalid")
            output_ids.add(socket_id)
            outputs.append({"socketId": socket_id, "valueType": value_type})
        if not outputs:
            _fail("surface.ir.registry.output.missing", item_path + "/outputs",
                  "registered operation must provide a typed output")

        parameters = []
        parameter_ids: set[str] = set()
        for parameter_index, parameter in enumerate(item["parameters"]):
            parameter_path = f"{item_path}/parameters/{parameter_index}"
            if (not isinstance(parameter, dict) or
                    set(parameter) != {"parameterId", "valueType", "default"}):
                _fail("surface.ir.registry.parameter.invalid", parameter_path,
                      "registered parameter has an unsupported shape")
            parameter_id = _identifier(
                parameter["parameterId"], parameter_path + "/parameterId",
                "surface.ir.registry.parameter.invalid")
            value_type = parameter["valueType"]
            if (parameter_id in parameter_ids or not isinstance(value_type, str) or
                    value_type not in PARAMETER_TYPES):
                _fail("surface.ir.registry.parameter.invalid", parameter_path,
                      "registered parameter identity or type is invalid")
            parameter_ids.add(parameter_id)
            _, default_value = _parameter_value(
                value_type, parameter["default"], parameter_path + "/default")
            parameters.append({"parameterId": parameter_id, "valueType": value_type,
                               "defaultValue": default_value})

        contract = {
            "operationId": operation_id,
            "semanticVersion": version,
            "implementationId": implementation_id,
            "inputs": sorted(inputs, key=lambda socket: socket["socketId"]),
            "outputs": sorted(outputs, key=lambda socket: socket["socketId"]),
            "parameters": sorted(parameters, key=lambda parameter: parameter["parameterId"]),
        }
        canonical = json.dumps(contract, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=False, allow_nan=False).encode("utf-8")
        key = (operation_id, version)
        if key in contracts:
            _fail("surface.ir.registry.operation.duplicate", item_path,
                  "operation ID and semantic version are duplicated")
        contracts[key] = {
            "implementationId": implementation_id,
            "inputs": {(socket["socketId"]): (socket["valueType"], socket["required"])
                       for socket in inputs},
            "outputs": {socket["socketId"]: socket["valueType"] for socket in outputs},
            "parameters": {parameter["parameterId"]: parameter["valueType"]
                           for parameter in parameters},
            "contractSha256": hashlib.sha256(canonical).hexdigest().upper(),
        }
    return contracts


def _validate_operation_contract(operation: dict[str, Any],
                                 contracts: dict[tuple[str, int], dict[str, Any]],
                                 path: str) -> None:
    key = (operation["operationId"], operation["semanticVersion"])
    contract = contracts.get(key)
    if contract is None:
        _fail("surface.ir.operation.registry.missing", path + "/operationId",
              "operation ID and semantic version are not registered")
    if operation["implementationId"] != contract["implementationId"]:
        _fail("surface.ir.operation.implementation.mismatch", path + "/implementationId",
              "operation implementation does not match the registry contract")
    input_signature = {
        item["socketId"]: (item["valueType"], item["required"])
        for item in operation["inputs"]
    }
    if input_signature != contract["inputs"]:
        _fail("surface.ir.operation.inputs.mismatch", path + "/inputs",
              "operation inputs do not match the registry contract")
    output_signature = {item["socketId"]: item["valueType"]
                        for item in operation["outputs"]}
    if output_signature != contract["outputs"]:
        _fail("surface.ir.operation.outputs.mismatch", path + "/outputs",
              "operation outputs do not match the registry contract")
    parameter_signature = {item["parameterId"]: item["valueType"]
                           for item in operation["parameters"]}
    if parameter_signature != contract["parameters"]:
        _fail("surface.ir.operation.parameters.mismatch", path + "/parameters",
              "operation parameters do not match the registry contract")
    existing_hash = operation.get("registryContractSha256")
    if existing_hash is not None and existing_hash != contract["contractSha256"]:
        _fail("surface.ir.registry.contract_hash.mismatch",
              path + "/registryContractSha256",
              "operation registry contract hash does not match the registry")
    operation["registryContractSha256"] = contract["contractSha256"]


def _validate_operation_requirements(operation: dict[str, Any], path: str) -> None:
    operation_id = operation["operationId"]
    context = SOURCE_CONTEXT_REQUIREMENTS.get(operation_id)
    if context is None:
        if operation_id.startswith("artifact.input."):
            _fail("surface.ir.context.contract.unsupported", path + "/operationId",
                  "input operation has no declared source-context contract")
        if "sourceContext" in operation:
            _fail("surface.ir.context.unexpected", path + "/sourceContext",
                  "operation is not permitted to declare a source context")
    elif operation.get("sourceContext") != context:
        _fail("surface.ir.context.contract.mismatch", path + "/sourceContext",
              "source context does not match the operation contract")

    if operation_id == TANGENT_TO_WORLD_NORMAL_OPERATION:
        expected_semantics = [{
            "socketId": "normal",
            "semantic": {
                "semanticType": "Normal",
                "coordinateSpace": "World",
                "normalization": "normalizeAtClosure",
            },
        }]
        if operation.get("outputSemantics") != expected_semantics:
            _fail("surface.ir.normal_map.semantic.contract_mismatch",
                  path + "/outputSemantics",
                  "tangent-to-world Normal Map must declare a World-space Normal output")

    dependencies = operation.get("resourceDependencies", [])
    if operation_id in FIXED_TEXTURE_RESOURCE_KEYS:
        expected = {
            "resourceKey": "artifact.material.texture." +
                           FIXED_TEXTURE_RESOURCE_KEYS[operation_id],
            **TEXTURE_RESOURCE_CONTRACTS,
        }
        if dependencies != [expected]:
            _fail("surface.ir.resource.contract.mismatch",
                  path + "/resourceDependencies",
                  "fixed texture dependency does not match its operation contract")
    elif operation_id == GENERIC_TEXTURE_OPERATION:
        if len(dependencies) != 1:
            _fail("surface.ir.resource.contract.missing",
                  path + "/resourceDependencies",
                  "generic Image Texture requires exactly one asset dependency")
        dependency = dependencies[0]
        expected_fields = {"resourceKey", "resourceId", "nodeId", *
                           GENERIC_TEXTURE_RESOURCE_CONTRACTS.keys()}
        expected_key = f"artifact.shadergraph.image.{operation['nodeId']}"
        if (set(dependency) != expected_fields or
                dependency["resourceKey"] != expected_key or
                dependency["nodeId"] != operation["nodeId"] or
                not ASSET_UUID.fullmatch(dependency["resourceId"]) or
                any(dependency.get(key) != value for key, value in
                    GENERIC_TEXTURE_RESOURCE_CONTRACTS.items())):
            _fail("surface.ir.resource.contract.mismatch",
                  path + "/resourceDependencies/0",
                  "generic Image Texture dependency does not match its node-scoped asset contract")
    elif operation_id.startswith("artifact.texture.sample."):
        _fail("surface.ir.resource.contract.unsupported", path + "/operationId",
              "texture operation has no declared resource contract")
    elif "resourceDependencies" in operation:
        _fail("surface.ir.resource.unexpected", path + "/resourceDependencies",
              "operation is not permitted to declare resource dependencies")


def _normalize_graph_parameter(raw: Any, path: str) -> dict[str, Any]:
    keys = {"parameterId", "valueType", "value", "bindings"}
    if not isinstance(raw, dict) or set(raw) != keys:
        _fail("surface.ir.graph_parameter.invalid", path,
              "graph parameter has an invalid shape")
    parameter_id = _identifier(raw["parameterId"], path + "/parameterId",
                                "surface.ir.graph_parameter.invalid")
    value_type = raw["valueType"]
    if (not isinstance(value_type, str) or
            value_type not in {"Float32", "Vector3F32", "Vector4F32"}):
        _fail("surface.ir.graph_parameter.type.unsupported", path + "/valueType",
              "graph parameter type is unsupported")
    _, value = _parameter_value(value_type, raw["value"], path + "/value")
    bindings = raw["bindings"]
    if not isinstance(bindings, list) or not bindings:
        _fail("surface.ir.graph_parameter.binding.required", path + "/bindings",
              "graph parameter requires at least one binding")
    normalized_bindings = []
    for index, binding in enumerate(bindings):
        binding_path = f"{path}/bindings/{index}"
        if (not isinstance(binding, dict) or set(binding) != {"nodeId", "parameterId"}):
            _fail("surface.ir.graph_parameter.binding.invalid", binding_path,
                  "graph parameter binding has an invalid shape")
        normalized_bindings.append({
            "nodeId": _identifier(binding["nodeId"], binding_path + "/nodeId",
                                   "surface.ir.graph_parameter.binding.invalid"),
            "parameterId": _identifier(binding["parameterId"], binding_path + "/parameterId",
                                       "surface.ir.graph_parameter.binding.invalid"),
        })
    binding_keys = [(item["nodeId"], item["parameterId"])
                    for item in normalized_bindings]
    if len(set(binding_keys)) != len(binding_keys):
        _fail("surface.ir.graph_parameter.binding.duplicate", path + "/bindings",
              "graph parameter binding is duplicated")
    return {"parameterId": parameter_id, "valueType": value_type, "value": value,
            "bindings": sorted(normalized_bindings,
                               key=lambda item: (item["nodeId"], item["parameterId"]))}


def _normalize_closure(raw: Any, path: str) -> tuple[dict[str, Any], set[tuple[str, str]]]:
    if not isinstance(raw, dict) or set(raw) != {"nodeId", "closureKind", "inputs"}:
        _fail("surface.ir.closure.shape.invalid", path, "closure has an invalid shape")
    node_id = _identifier(raw["nodeId"], path + "/nodeId", "surface.ir.closure.invalid")
    closure_kind = raw["closureKind"]
    if not isinstance(closure_kind, str):
        _fail("surface.ir.closure.kind.unsupported", path + "/closureKind",
              "closure kind is not supported by this IR version")
    schema = CLOSURE_INPUTS.get(closure_kind)
    if schema is None:
        _fail("surface.ir.closure.kind.unsupported", path + "/closureKind",
              "closure kind is not supported by this IR version")
    raw_inputs = raw["inputs"]
    if not isinstance(raw_inputs, dict) or set(raw_inputs) != set(schema):
        _fail("surface.ir.closure.inputs.invalid", path + "/inputs",
              "closure inputs must match its typed socket schema")
    inputs = {}
    roots: set[tuple[str, str]] = set()
    for socket_id in sorted(schema):
        raw_operand = raw_inputs[socket_id]
        expected_fields = ({"valueType", "operand", "semantic"}
                           if socket_id == "normal" else {"valueType", "operand"})
        if not isinstance(raw_operand, dict) or set(raw_operand) != expected_fields:
            _fail("surface.ir.closure.input.invalid",
                  path + "/inputs/" + _pointer(socket_id),
                  "closure socket record does not match its typed schema")
        if raw_operand["valueType"] != schema[socket_id]:
            _fail("surface.ir.type.mismatch",
                  path + "/inputs/" + _pointer(socket_id) + "/valueType",
                  "closure socket valueType does not match its schema")
        normalized_operand, operand_roots = _normalize_operand(
            raw_operand["operand"], schema[socket_id],
            path + "/inputs/" + _pointer(socket_id) + "/operand")
        inputs[socket_id] = {"valueType": schema[socket_id],
                             "operand": normalized_operand}
        if socket_id == "normal":
            semantic = _normalize_value_semantic(
                raw_operand["semantic"], path + "/inputs/normal/semantic")
            if (semantic["coordinateSpace"] != "World" or
                    semantic["normalization"] != "normalizeAtClosure"):
                _fail("surface.ir.normal.contract.unsupported",
                      path + "/inputs/normal/semantic",
                      "surface closures require a World-space Normal normalized at closure evaluation")
            inputs[socket_id]["semantic"] = semantic
        roots.update(operand_roots)
    return {"nodeId": node_id, "closureKind": closure_kind, "inputs": inputs}, roots


def _normalize_mix(raw: Any, path: str) -> tuple[dict[str, Any], set[tuple[str, str]]]:
    if (not isinstance(raw, dict) or
            set(raw) != {"nodeId", "factor", "factorPolicy", "a", "b"}):
        _fail("surface.ir.mix.shape.invalid", path, "surface mix has an invalid shape")
    node_id = _identifier(raw["nodeId"], path + "/nodeId", "surface.ir.mix.invalid")
    if raw["factorPolicy"] != "saturate01":
        _fail("surface.ir.mix.factor_policy.unsupported", path + "/factorPolicy",
              "surface mix factor policy is unsupported")
    factor, roots = _normalize_operand(raw["factor"], "Float", path + "/factor")
    branches = []
    for key in ("a", "b"):
        branch_path = path + "/" + key
        branch = raw[key]
        if not isinstance(branch, dict) or set(branch) != {"nodeId"}:
            _fail("surface.ir.mix.branch.invalid", branch_path,
                  "surface branch must reference a closure or mix node")
        branches.append(_identifier(branch["nodeId"], branch_path + "/nodeId",
                                    "surface.ir.reference.invalid"))
    return {"nodeId": node_id, "factor": factor, "factorPolicy": "saturate01",
            "a": {"nodeId": branches[0]}, "b": {"nodeId": branches[1]}}, roots


def normalize_surface_ir(raw: Any, operation_registry: Any) -> tuple[dict[str, Any], str]:
    """Validate and canonicalize a typed, backend-neutral surface program."""
    operation_contracts = _load_operation_contracts(operation_registry)
    if (not isinstance(raw, dict) or
            set(raw) != {"schemaId", "schemaVersion", "valueOperations",
                         "graphParameters", "closures", "mixes", "output"} or
            raw.get("schemaId") != SCHEMA_ID or
            isinstance(raw.get("schemaVersion"), bool) or
            not isinstance(raw.get("schemaVersion"), int) or
            raw.get("schemaVersion") != SCHEMA_VERSION):
        _fail("surface.ir.schema.unsupported", "/",
              "surface IR schema is unsupported or has an invalid shape")

    raw_operations = raw["valueOperations"]
    raw_graph_parameters = raw["graphParameters"]
    raw_closures = raw["closures"]
    raw_mixes = raw["mixes"]
    if not all(isinstance(items, list) for items in
               (raw_operations, raw_graph_parameters, raw_closures, raw_mixes)):
        _fail("surface.ir.collection.invalid", "/",
              "surface IR collections must be arrays")
    if len(raw_operations) > MAX_VALUE_OPERATIONS:
        _fail("surface.ir.limit.exceeded", "/valueOperations",
              "value operation count exceeds the prototype bound")
    if len(raw_closures) + len(raw_mixes) > MAX_SURFACE_NODES:
        _fail("surface.ir.limit.exceeded", "/closures",
              "surface node count exceeds the prototype bound")

    operations: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(raw_operations):
        path = f"/valueOperations/{index}"
        operation, _ = _normalize_operation(item, path)
        _validate_operation_contract(operation, operation_contracts, path)
        _validate_operation_requirements(operation, path)
        node_id = operation["nodeId"]
        if node_id in operations:
            if operations[node_id] != operation:
                _fail("surface.ir.operation.conflict", path + "/nodeId",
                      "merged value programs disagree about a shared operation")
            continue
        operations[node_id] = operation

    graph_parameters: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(raw_graph_parameters):
        parameter = _normalize_graph_parameter(item, f"/graphParameters/{index}")
        parameter_id = parameter["parameterId"]
        if parameter_id in graph_parameters and graph_parameters[parameter_id] != parameter:
            _fail("surface.ir.graph_parameter.conflict",
                  f"/graphParameters/{index}/parameterId",
                  "merged value programs disagree about a shared parameter")
        graph_parameters[parameter_id] = parameter

    shared_parameter_bindings: dict[tuple[str, str], str] = {}
    for parameter_id, parameter in graph_parameters.items():
        for binding in parameter["bindings"]:
            binding_key = (binding["nodeId"], binding["parameterId"])
            if binding_key in shared_parameter_bindings:
                _fail("surface.ir.graph_parameter.binding.duplicate",
                      "/graphParameters",
                      "node parameter is bound to more than one graph parameter")
            shared_parameter_bindings[binding_key] = parameter_id

    outputs: dict[tuple[str, str], str] = {}
    output_semantics: dict[tuple[str, str], dict[str, str]] = {}
    for node_id, operation in operations.items():
        for output in operation["outputs"]:
            key = (node_id, output["socketId"])
            outputs[key] = output["valueType"]
        for semantic_output in operation.get("outputSemantics", []):
            output_semantics[(node_id, semantic_output["socketId"])] = \
                semantic_output["semantic"]

    operation_dependency_nodes: dict[str, set[str]] = {}
    consumers: dict[str, set[str]] = {node_id: set() for node_id in operations}
    for node_id, operation in operations.items():
        dependencies = set()
        for item in operation["inputs"]:
            producer = item["producer"]
            if producer is None:
                if item["required"] or item["defaultValue"] is None:
                    _fail("surface.ir.operation.input.missing",
                          f"/valueOperations/{node_id}/inputs/{item['socketId']}",
                          "value input has no source")
                continue
            key = (producer["nodeId"], producer["socketId"])
            producer_type = outputs.get(key)
            if producer_type is None:
                _fail("surface.ir.reference.missing",
                      f"/valueOperations/{node_id}/inputs/{item['socketId']}/producer",
                      "value producer output does not exist")
            if producer_type != item["valueType"]:
                _fail("surface.ir.type.mismatch",
                      f"/valueOperations/{node_id}/inputs/{item['socketId']}/producer",
                      "value producer type does not match its input")
            dependencies.add(producer["nodeId"])
            consumers[producer["nodeId"]].add(node_id)
        operation_dependency_nodes[node_id] = dependencies
        for parameter in operation["parameters"]:
            graph_parameter_id = parameter["graphParameterId"]
            if graph_parameter_id is not None:
                shared = graph_parameters.get(graph_parameter_id)
                if shared is None or shared["valueType"] != parameter["valueType"]:
                    _fail("surface.ir.parameter.reference.invalid",
                          f"/valueOperations/{node_id}/parameters/{parameter['parameterId']}/graphParameterId",
                          "shared parameter is missing or has a different type")
                if shared_parameter_bindings.get((node_id, parameter["parameterId"])) != graph_parameter_id:
                    _fail("surface.ir.parameter.binding.invalid",
                          f"/valueOperations/{node_id}/parameters/{parameter['parameterId']}/graphParameterId",
                          "shared parameter binding does not include this operation parameter")

    indegree = {node_id: len(dependencies)
                for node_id, dependencies in operation_dependency_nodes.items()}
    ready = [node_id for node_id, degree in indegree.items() if degree == 0]
    heapq.heapify(ready)
    ordered_operations = []
    while ready:
        node_id = heapq.heappop(ready)
        ordered_operations.append(operations[node_id])
        for consumer in sorted(consumers[node_id]):
            indegree[consumer] -= 1
            if indegree[consumer] == 0:
                heapq.heappush(ready, consumer)
    if len(ordered_operations) != len(operations):
        _fail("surface.ir.value_cycle", "/valueOperations",
              "value expression graph contains a cycle")

    referenced_graph_parameters = {
        parameter["graphParameterId"]
        for operation in ordered_operations for parameter in operation["parameters"]
        if parameter["graphParameterId"] is not None
    }
    if referenced_graph_parameters != set(graph_parameters):
        _fail("surface.ir.graph_parameter.unused", "/graphParameters",
              "surface value program has an unreferenced or unavailable graph parameter")
    operation_parameter_bindings = {
        (operation["nodeId"], parameter["parameterId"])
        for operation in ordered_operations for parameter in operation["parameters"]
        if parameter["graphParameterId"] is not None
    }
    if set(shared_parameter_bindings) != operation_parameter_bindings:
        _fail("surface.ir.graph_parameter.binding.invalid", "/graphParameters",
              "graph parameter bindings do not match the value operations")

    closures: dict[str, dict[str, Any]] = {}
    mixes: dict[str, dict[str, Any]] = {}
    value_roots: set[tuple[str, str]] = set()
    for index, item in enumerate(raw_closures):
        closure, roots = _normalize_closure(item, f"/closures/{index}")
        if closure["nodeId"] in closures:
            _fail("surface.ir.node.duplicate", f"/closures/{index}/nodeId",
                  "surface node ID is duplicated")
        closures[closure["nodeId"]] = closure
        value_roots.update(roots)
    for index, item in enumerate(raw_mixes):
        mix, roots = _normalize_mix(item, f"/mixes/{index}")
        if mix["nodeId"] in mixes or mix["nodeId"] in closures:
            _fail("surface.ir.node.duplicate", f"/mixes/{index}/nodeId",
                  "surface node ID is duplicated")
        mixes[mix["nodeId"]] = mix
        value_roots.update(roots)

    output = raw["output"]
    if (not isinstance(output, dict) or
            set(output) != {"surface", "displacement", "volume"}):
        _fail("surface.ir.output.invalid", "/output",
              "surface output must declare surface, displacement, and volume")
    surface_ref = output["surface"]
    if not isinstance(surface_ref, dict) or set(surface_ref) != {"nodeId"}:
        _fail("surface.ir.output.surface.invalid", "/output/surface",
              "surface output must select a closure or mix node")
    surface_node_id = _identifier(surface_ref["nodeId"], "/output/surface/nodeId",
                                  "surface.ir.reference.invalid")
    if surface_node_id not in closures and surface_node_id not in mixes:
        _fail("surface.ir.output.surface.missing", "/output/surface/nodeId",
              "selected surface node does not exist")

    displacement = None
    if output["displacement"] is not None:
        displacement, roots = _normalize_operand(output["displacement"], "Vector3",
                                                 "/output/displacement")
        value_roots.update(roots)
    if output["volume"] is not None:
        _fail("surface.ir.output.volume.unsupported", "/output/volume",
              "volume closure evaluation is not implemented in this prototype")

    reachable_surface: set[str] = set()
    pending_surface = [surface_node_id]
    while pending_surface:
        current = pending_surface.pop()
        if current in reachable_surface:
            continue
        reachable_surface.add(current)
        mix = mixes.get(current)
        if mix:
            pending_surface.extend((mix["a"]["nodeId"], mix["b"]["nodeId"]))
    if reachable_surface != set(closures) | set(mixes):
        _fail("surface.ir.node.unreachable", "/closures",
              "surface IR contains nodes outside the selected Surface output")
    if not closures:
        _fail("surface.ir.closure.missing", "/closures",
              "selected Surface output requires at least one closure")

    for node_id, mix in mixes.items():
        for branch in (mix["a"]["nodeId"], mix["b"]["nodeId"]):
            if branch not in closures and branch not in mixes:
                _fail("surface.ir.mix.branch.missing",
                      f"/mixes/{node_id}", "surface mix branch does not exist")
    mix_dependencies = {
        node_id: {branch for branch in (mix["a"]["nodeId"], mix["b"]["nodeId"])
                  if branch in mixes}
        for node_id, mix in mixes.items()
    }
    mix_consumers: dict[str, set[str]] = {node_id: set() for node_id in mixes}
    for node_id, dependencies in mix_dependencies.items():
        for dependency in dependencies:
            mix_consumers[dependency].add(node_id)
    mix_indegree = {node_id: len(dependencies)
                    for node_id, dependencies in mix_dependencies.items()}
    mix_ready = [node_id for node_id, degree in mix_indegree.items() if degree == 0]
    heapq.heapify(mix_ready)
    visited_mixes = 0
    while mix_ready:
        node_id = heapq.heappop(mix_ready)
        visited_mixes += 1
        for consumer in sorted(mix_consumers[node_id]):
            mix_indegree[consumer] -= 1
            if mix_indegree[consumer] == 0:
                heapq.heappush(mix_ready, consumer)
    if visited_mixes != len(mixes):
        _fail("surface.ir.mix_cycle", "/mixes", "surface mix graph contains a cycle")

    typed_root_operands: list[tuple[dict[str, Any], str]] = []
    typed_normal_operands: list[
        tuple[dict[str, Any], dict[str, str], str]] = []
    for closure in closures.values():
        for socket_id, item in closure["inputs"].items():
            operand_path = f"/closures/{closure['nodeId']}/inputs/{socket_id}"
            typed_root_operands.append((item["operand"], operand_path))
            if socket_id == "normal":
                typed_normal_operands.append((item["operand"], item["semantic"],
                                              operand_path + "/semantic"))
    for mix in mixes.values():
        typed_root_operands.append((mix["factor"], f"/mixes/{mix['nodeId']}/factor"))
    if displacement is not None:
        typed_root_operands.append((displacement, "/output/displacement"))

    value_output_types = outputs
    for operand, path in typed_root_operands:
        producer = operand.get("producer")
        if producer is None:
            continue
        key = (producer["nodeId"], producer["socketId"])
        actual_type = value_output_types.get(key)
        if actual_type is None:
            _fail("surface.ir.reference.missing", path + "/producer",
                  "typed value producer output does not exist")
        if actual_type != operand["valueType"]:
            _fail("surface.ir.type.mismatch", path + "/producer",
                  "typed value producer does not match the surface socket")
    for operand, expected_semantic, path in typed_normal_operands:
        producer = operand.get("producer")
        if producer is None:
            continue
        key = (producer["nodeId"], producer["socketId"])
        actual_semantic = output_semantics.get(key)
        if actual_semantic != expected_semantic:
            _fail("surface.ir.semantic.mismatch", path,
                  "Normal producer semantic does not match the closure input space")
    for node_id, socket_id in value_roots:
        if (node_id, socket_id) not in value_output_types:
            _fail("surface.ir.reference.missing", "/valueOperations",
                  "closure input references an unavailable value output")
    active_value_nodes = set()
    pending_values = [node_id for node_id, _ in value_roots]
    while pending_values:
        node_id = pending_values.pop()
        if node_id in active_value_nodes:
            continue
        active_value_nodes.add(node_id)
        pending_values.extend(operation_dependency_nodes[node_id])
    if active_value_nodes != set(operations):
        _fail("surface.ir.value.unreachable", "/valueOperations",
              "value program contains expressions unused by the surface outputs")

    if (set(closures) | set(mixes)) & set(operations):
        _fail("surface.ir.node.identity.collision", "/valueOperations",
              "value and surface node IDs must be globally unique")

    normalized = {
        "schemaId": SCHEMA_ID,
        "schemaVersion": SCHEMA_VERSION,
        "valueOperations": ordered_operations,
        "graphParameters": [graph_parameters[key]
                            for key in sorted(graph_parameters)],
        "closures": [closures[key] for key in sorted(closures)],
        "mixes": [mixes[key] for key in sorted(mixes)],
        "output": {"surface": {"nodeId": surface_node_id},
                   "displacement": displacement, "volume": None},
    }
    canonical = json.dumps(normalized, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False).encode("utf-8")
    return normalized, hashlib.sha256(canonical).hexdigest().upper()


def assemble_surface_ir(
    typed_value_programs: list[dict[str, Any]],
    closures: list[dict[str, Any]],
    mixes: list[dict[str, Any]],
    output: dict[str, Any],
    operation_registry: Any,
) -> tuple[dict[str, Any], str]:
    """Merge selected-output typed value programs into one surface program."""
    if not isinstance(typed_value_programs, list):
        _fail("surface.ir.value_program.invalid", "/typedValuePrograms",
              "typed value programs must be an array")
    operations = []
    graph_parameters_by_id: dict[str, dict[str, Any]] = {}
    for index, program in enumerate(typed_value_programs):
        path = f"/typedValuePrograms/{index}"
        output_operand(program)
        raw_operations = program.get("operations")
        raw_parameters = program.get("graphParameters", [])
        if not isinstance(raw_operations, list) or not isinstance(raw_parameters, list):
            _fail("surface.ir.value_program.invalid", path,
                  "typed value program collections are invalid")
        operations.extend(raw_operations)
        for parameter_index, raw_parameter in enumerate(raw_parameters):
            normalized_parameter = _normalize_graph_parameter(
                raw_parameter, f"{path}/graphParameters/{parameter_index}")
            parameter_id = normalized_parameter["parameterId"]
            previous = graph_parameters_by_id.get(parameter_id)
            if previous is None:
                graph_parameters_by_id[parameter_id] = normalized_parameter
                continue
            if (previous["valueType"] != normalized_parameter["valueType"] or
                    previous["value"] != normalized_parameter["value"]):
                _fail("surface.ir.graph_parameter.conflict",
                      f"{path}/graphParameters/{parameter_index}/parameterId",
                      "merged value programs disagree about a shared parameter value")
            bindings = {
                (binding["nodeId"], binding["parameterId"]): binding
                for binding in previous["bindings"]
            }
            for binding in normalized_parameter["bindings"]:
                key = (binding["nodeId"], binding["parameterId"])
                bindings[key] = binding
            previous["bindings"] = [bindings[key] for key in sorted(bindings)]
    raw_surface_ir = {
        "schemaId": SCHEMA_ID,
        "schemaVersion": SCHEMA_VERSION,
        "valueOperations": operations,
        "graphParameters": [graph_parameters_by_id[key]
                            for key in sorted(graph_parameters_by_id)],
        "closures": closures,
        "mixes": mixes,
        "output": output,
    }
    return normalize_surface_ir(raw_surface_ir, operation_registry)


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("surface_ir", type=Path)
    parser.add_argument("--registry", type=Path,
                        default=Path(__file__).with_name("registry.json"))
    args = parser.parse_args()
    try:
        raw = json.loads(args.surface_ir.read_text(encoding="utf-8"))
        registry = json.loads(args.registry.read_text(encoding="utf-8"))
        normalized, digest = normalize_surface_ir(raw, registry)
    except (OSError, json.JSONDecodeError, SurfaceIRDiagnostic) as error:
        if isinstance(error, SurfaceIRDiagnostic):
            print(json.dumps(error.to_json(), ensure_ascii=False, sort_keys=True))
            return 2
        print(str(error))
        return 2
    print(json.dumps({"surfaceIR": normalized, "semanticHashSha256": digest},
                     ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())

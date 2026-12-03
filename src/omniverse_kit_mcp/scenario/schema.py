"""JSON Schema for scenario YAML validation."""

from __future__ import annotations

SCENARIO_SCHEMA: dict = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://example.com/isaacsim/scenario.schema.json",
    "type": "object",
    "required": ["apiVersion", "kind", "metadata", "spec"],
    "additionalProperties": False,
    "properties": {
        "apiVersion": {"const": "isaacsim.validation/v1"},
        "kind": {"const": "Scenario"},
        "metadata": {
            "type": "object",
            "required": ["id", "name"],
            "additionalProperties": False,
            "properties": {
                "id": {"type": "string", "pattern": "^[a-zA-Z0-9_.-]+$"},
                "name": {"type": "string", "minLength": 1},
                "tags": {"type": "array", "items": {"type": "string"}},
            },
        },
        "spec": {
            "type": "object",
            "required": ["assert"],
            "additionalProperties": False,
            "properties": {
                "defaults": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "stepTimeoutSeconds": {"type": "number", "minimum": 1},
                        "scenarioTimeoutSeconds": {"type": "number", "minimum": 1},
                        "failFast": {"type": "boolean"},
                    },
                },
                "variables": {"type": "object", "additionalProperties": True},
                "arrange": {"$ref": "#/$defs/stepList"},
                "act": {"$ref": "#/$defs/stepList"},
                "assert": {"$ref": "#/$defs/stepList"},
                "cleanup": {"$ref": "#/$defs/stepList"},
            },
        },
    },
    "$defs": {
        "robotDrivePhysicsArgs": {'additionalProperties': False,
 'oneOf': [{'required': ['waypoints']}, {'required': ['path_step_id']}],
 'properties': {'arrival_tolerance': {'anyOf': [{'exclusiveMinimum': 0, 'type': 'number'},
                                                {'pattern': '^\\$\\{variables\\.\\w+\\}$',
                                                 'type': 'string'}]},
                'lookahead': {'anyOf': [{'exclusiveMinimum': 0, 'type': 'number'},
                                        {'pattern': '^\\$\\{variables\\.\\w+\\}$', 'type': 'string'}]},
                'max_angular': {'anyOf': [{'exclusiveMinimum': 0, 'type': 'number'},
                                          {'pattern': '^\\$\\{variables\\.\\w+\\}$', 'type': 'string'}]},
                'max_linear': {'anyOf': [{'exclusiveMinimum': 0, 'type': 'number'},
                                         {'pattern': '^\\$\\{variables\\.\\w+\\}$', 'type': 'string'}]},
                'path_step_id': {'minLength': 1, 'type': 'string'},
                'prim_path': {'minLength': 1, 'type': 'string'},
                'timeout_s': {'anyOf': [{'exclusiveMinimum': 0, 'type': 'number'},
                                        {'pattern': '^\\$\\{variables\\.\\w+\\}$', 'type': 'string'}]},
                'waypoints': {'anyOf': [{'items': {'items': {'type': 'number'},
                                                   'maxItems': 3,
                                                   'minItems': 3,
                                                   'type': 'array'},
                                         'minItems': 2,
                                         'type': 'array'},
                                        {'pattern': '^\\$\\{variables\\.\\w+\\}$', 'type': 'string'}]},
                'wheel_base': {'anyOf': [{'exclusiveMinimum': 0, 'type': 'number'},
                                         {'pattern': '^\\$\\{variables\\.\\w+\\}$', 'type': 'string'}]},
                'wheel_radius': {'anyOf': [{'exclusiveMinimum': 0, 'type': 'number'},
                                           {'pattern': '^\\$\\{variables\\.\\w+\\}$',
                                            'type': 'string'}]}},
 'required': ['prim_path'],
 'type': 'object'},
        "jobStatusArgs": {'type': 'object',
 'additionalProperties': False,
 'properties': {'job_id': {'type': 'string', 'minLength': 1},
                'navigate_step_id': {'type': 'string', 'minLength': 1},
                'source_step_id': {'type': 'string', 'minLength': 1},
                'expected_status': {'enum': ['pending', 'running', 'done', 'error', 'canceled']},
                'min_progress': {'type': 'number', 'minimum': 0, 'maximum': 1},
                'expected_result': {'type': 'object', 'minProperties': 1},
                'poll_interval_s': {'type': 'number', 'minimum': 0, 'maximum': 60},
                'max_polls': {'type': 'integer', 'minimum': 1, 'maximum': 10000}},
 'oneOf': [{'required': ['job_id']}, {'required': ['navigate_step_id']}, {'required': ['source_step_id']}],
 'allOf': [{'if': {'required': ['expected_result']},
            'then': {'required': ['expected_status'], 'properties': {'expected_status': {'const': 'done'}}}}]},
        "jobCancelArgs": {'type': 'object',
 'additionalProperties': False,
 'properties': {'job_id': {'type': 'string', 'minLength': 1},
                'source_step_id': {'type': 'string', 'minLength': 1},
                'allow_missing': {'type': 'boolean'}},
 'oneOf': [{'required': ['job_id']}, {'required': ['source_step_id']}]},

        "physicsOverlapReportArgs": {'type': 'object',
 'required': ['prim_path', 'against_prim_paths'],
 'additionalProperties': False,
 'properties': {'prim_path': {'type': 'string', 'minLength': 1},
                'against_prim_paths': {'oneOf': [{'type': 'array',
                                                  'minItems': 1,
                                                  'maxItems': 16,
                                                  'items': {'type': 'string', 'minLength': 1}},
                                                 {'type': 'string',
                                                  'pattern': '^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$'}]},
                'max_hits': {'oneOf': [{'type': 'integer', 'minimum': 1, 'maximum': 4096},
                                       {'type': 'string',
                                        'pattern': '^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$'}]},
                'expected_overlap': {'type': 'boolean'}}},
        "physicsObserveInteractionArgs": {'type': 'object', 'additionalProperties': False, 'required': ['body_prim_path', 'actor_root_prim_path'], 'properties': {'body_prim_path': {'type': 'string', 'minLength': 1}, 'actor_root_prim_path': {'type': 'string', 'minLength': 1}, 'duration_s': {'type': 'number', 'exclusiveMinimum': 0, 'maximum': 120}, 'timeout_s': {'type': 'number', 'exclusiveMinimum': 0, 'maximum': 300}, 'direction': {'type': 'array', 'items': {'type': 'number'}, 'minItems': 3, 'maxItems': 3}, 'max_samples': {'type': 'integer', 'minimum': 2, 'maximum': 12000}, 'min_displacement_m': {'type': 'number', 'minimum': 0}, 'min_contact_force_n': {'type': 'number', 'minimum': 0}, 'max_lateral_drift_m': {'type': ['number', 'null'], 'minimum': 0}, 'max_contact_force_n': {'type': ['number', 'null'], 'minimum': 0}, 'max_final_speed_mps': {'type': ['number', 'null'], 'minimum': 0}}},
        "stepList": {"type": "array", "items": {"$ref": "#/$defs/step"}},
        "step": {
            "type": "object",
            "required": ["id", "module", "action", "args"],
            "additionalProperties": False,
            "properties": {
                "id": {"type": "string"},
                "module": {
                    "type": "string",
                    "enum": [
                        "stage",
                        "viewport",
                        "lakehouse",
                        "extension",
                        "simulation",
                        "robot",
                        "job",
                        "asset",
                        "character",
                        "window",
                        "navigation",
                        "sensor",
                        "physics",
                        "lighting",
                        "material",
                        "replicator",
                        "omnigraph",
                        "content",
                    ],
                },
                "action": {"type": "string"},
                "args": {"type": "object"},
                "timeoutSeconds": {"type": "number", "minimum": 1},
                "continueOnFailure": {"type": "boolean"},
                "ifStepPassed": {"type": "string", "minLength": 1},
                "idempotent": {"type": "boolean"},
                "retries": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "maxAttempts": {"type": "integer", "minimum": 1},
                        "initialBackoffSeconds": {"type": "number", "minimum": 0},
                        "maxBackoffSeconds": {"type": "number", "minimum": 0},
                    },
                },
            },
            "allOf": [
                {'if': {'properties': {'module': {'const': 'robot'}, 'action': {'const': 'drive_physics'}}, 'required': ['module', 'action']}, 'then': {'properties': {'args': {'$ref': '#/$defs/robotDrivePhysicsArgs'}}}},
                {'if': {'properties': {'module': {'const': 'job'}, 'action': {'const': 'status'}}, 'required': ['module', 'action']}, 'then': {'properties': {'args': {'$ref': '#/$defs/jobStatusArgs'}}}},
                {'if': {'properties': {'module': {'const': 'job'}, 'action': {'const': 'cancel'}}, 'required': ['module', 'action']}, 'then': {'properties': {'args': {'$ref': '#/$defs/jobCancelArgs'}}}},

                {'if': {'properties': {'module': {'const': 'physics'}, 'action': {'const': 'overlap_report'}}, 'required': ['module', 'action']}, 'then': {'properties': {'args': {'$ref': '#/$defs/physicsOverlapReportArgs'}}}},
                {'if': {'properties': {'module': {'const': 'physics'}, 'action': {'const': 'observe_interaction'}}, 'required': ['module', 'action']}, 'then': {'properties': {'args': {'$ref': '#/$defs/physicsObserveInteractionArgs'}}}},
                {'if': {'properties': {'module': {'const': 'simulation'}, 'action': {'const': 'stage_place_on_support'}}, 'required': ['module', 'action']}, 'then': {'properties': {'args': {'$ref': '#/$defs/stagePlaceOnSupportArgs'}}}},
                {"if": {"properties": {"module": {"const": "stage"}, "action": {"const": "placement_validation_report"}}, "required": ["module", "action"]}, "then": {"properties": {"args": {"$ref": "#/$defs/stagePlacementValidationArgs"}}}},
                {'if': {'properties': {'module': {'const': 'extension'}, 'action': {'const': 'path_update'}}, 'required': ['module', 'action']}, 'then': {'properties': {'args': {'type': 'object', 'required': ['extension_path'], 'additionalProperties': False, 'properties': {'extension_path': {'type': 'string', 'minLength': 1}, 'remove': {'type': 'boolean'}, 'dry_run': {'type': 'boolean'}}}}}},
                {
                    "if": {
                        "properties": {
                            "module": {"const": "asset"},
                            "action": {"const": "external_search"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/externalAssetSearchArgs"}}},
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "asset"},
                            "action": {"const": "external_download"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/externalAssetDownloadArgs"}}},
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "asset"},
                            "action": {"const": "external_convert"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/externalAssetConvertArgs"}}},
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "asset"},
                            "action": {"const": "official_sync_status"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {
                        "properties": {"args": {"$ref": "#/$defs/officialAssetSyncStatusArgs"}}
                    },
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "asset"},
                            "action": {"const": "official_search"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/officialAssetSearchArgs"}}},
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "asset"},
                            "action": {"const": "official_resolve"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/officialAssetResolveArgs"}}},
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "asset"},
                            "action": {"const": "official_get"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/officialAssetGetArgs"}}},
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "asset"},
                            "action": {"const": "official_verify"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/officialAssetVerifyArgs"}}},
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "viewport"},
                            "action": {"const": "capture"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/viewportCaptureArgs"}}},
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "viewport"},
                            "action": {"const": "frame_prims"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/viewportFramePrimsArgs"}}},
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "viewport"},
                            "action": {"const": "set_camera_lookat"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/viewportSetCameraLookatArgs"}}},
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "viewport"},
                            "action": {"const": "capture_assert"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/viewportCaptureAssertArgs"}}},
                },
                {
                    "if": {"properties": {"module": {"const": "replicator"}, "action": {"const": "release"}},
                           "required": ["module", "action"]},
                    "then": {"properties": {"args": {"$ref": "#/$defs/replicatorReleaseArgs"}}},
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "sensor"},
                            "action": {"const": "release_annotators"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/sensorReleaseAnnotatorsArgs"}}},
                },
                {
                    "if": {
                        "properties": {
                            "module": {"const": "sensor"},
                            "action": {"const": "lidar_get_point_cloud"},
                        },
                        "required": ["module", "action"],
                    },
                    "then": {"properties": {"args": {"$ref": "#/$defs/sensorLidarPointCloudArgs"}}},
                },
            ],
        },
        "stagePlaceOnSupportArgs": {'type': 'object',
 'additionalProperties': False,
 'required': ['prim_path', 'support_prim_path', 'horizontal_position_m'],
 'properties': {'prim_path': {'type': 'string', 'minLength': 1},
                'support_prim_path': {'type': 'string', 'minLength': 1},
                'obstacle_prim_paths': {'type': 'array',
                                        'minItems': 0,
                                        'maxItems': 256,
                                        'items': {'type': 'string', 'minLength': 1}},
                'horizontal_position_m': {'oneOf': [{'type': 'array',
                                                     'minItems': 2,
                                                     'maxItems': 2,
                                                     'items': {'type': 'number'}},
                                                    {'type': 'string',
                                                     'pattern': '^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$'}]},
                'dry_run': {'type': 'boolean'},
                'expected_fingerprint': {'type': ['string', 'null']},
                'search_radius_m': {'type': 'number', 'minimum': 0},
                'min_clearance_m': {'type': 'number', 'minimum': 0},
                'support_margin_m': {'type': 'number', 'minimum': 0},
                'support_gap_m': {'type': 'number', 'minimum': 0},
                'grid_step_m': {'type': 'number', 'exclusiveMinimum': 0},
                'include_purposes': {'type': 'array',
                                     'minItems': 1,
                                     'items': {'enum': ['default', 'render', 'proxy', 'guide']}},
                'reference_include_purposes': {'type': 'array',
                                               'minItems': 1,
                                               'items': {'enum': ['default', 'render', 'proxy', 'guide']}},
                'obstacle_scope_prim_path': {'type': ['string', 'null'], 'minLength': 1},
                'obstacle_exclude_prim_paths': {'oneOf': [{'type': 'array',
                                                           'maxItems': 256,
                                                           'items': {'type': 'string', 'minLength': 1}},
                                                          {'type': 'string',
                                                           'pattern': '^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$'}]},
                'max_obstacle_points': {'type': 'integer', 'minimum': 1, 'maximum': 8000000},
                'preview_step_id': {'type': 'string', 'minLength': 1}},
 'anyOf': [{'required': ['obstacle_prim_paths'], 'properties': {'obstacle_prim_paths': {'minItems': 1}}},
           {'required': ['obstacle_scope_prim_path'],
            'properties': {'obstacle_scope_prim_path': {'type': 'string', 'minLength': 1}}}]},
        "stagePlacementValidationArgs": {
            "type": "object",
            "required": [
                "subject_prim_paths"
            ],
            "additionalProperties": False,
            "properties": {
                "subject_prim_paths": {
                    "oneOf": [
                        {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "minLength": 1
                            },
                            "minItems": 1
                        },
                        {
                            "type": "string",
                            "pattern": "^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$"
                        }
                    ]
                },
                "container_prim_path": {
                    "type": [
                        "string",
                        "null"
                    ],
                    "minLength": 1
                },
                "support_prim_path": {
                    "type": [
                        "string",
                        "null"
                    ],
                    "minLength": 1
                },
                "obstacle_prim_paths": {
                    "oneOf": [
                        {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "minLength": 1
                            },
                            "minItems": 0
                        },
                        {
                            "type": "string",
                            "pattern": "^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$"
                        }
                    ]
                },
                "checks": {
                    "oneOf": [
                        {
                            "type": "array",
                            "items": {
                                "enum": [
                                    "containment",
                                    "clearance",
                                    "on_floor"
                                ]
                            },
                            "minItems": 1
                        },
                        {
                            "type": "string",
                            "pattern": "^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$"
                        }
                    ]
                },
                "include_purposes": {
                    "oneOf": [
                        {
                            "type": "array",
                            "items": {
                                "enum": [
                                    "default",
                                    "render",
                                    "proxy",
                                    "guide"
                                ]
                            },
                            "minItems": 1
                        },
                        {
                            "type": "string",
                            "pattern": "^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$"
                        }
                    ]
                },
                "reference_include_purposes": {
                    "oneOf": [
                        {
                            "type": "array",
                            "items": {
                                "enum": [
                                    "default",
                                    "render",
                                    "proxy",
                                    "guide"
                                ]
                            },
                            "minItems": 1
                        },
                        {
                            "type": "null"
                        },
                        {
                            "type": "string",
                            "pattern": "^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$"
                        }
                    ]
                },
                "containment_axes": {
                    "oneOf": [
                        {
                            "type": "array",
                            "items": {
                                "enum": [
                                    "x",
                                    "y",
                                    "z"
                                ]
                            },
                            "minItems": 1
                        },
                        {
                            "type": "string",
                            "pattern": "^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$"
                        }
                    ]
                },
                "margin_m": {
                    "oneOf": [
                        {
                            "type": "number",
                            "minimum": 0
                        },
                        {
                            "type": "string",
                            "pattern": "^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$"
                        }
                    ]
                },
                "min_clearance_m": {
                    "oneOf": [
                        {
                            "type": "number",
                            "minimum": 0
                        },
                        {
                            "type": "string",
                            "pattern": "^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$"
                        }
                    ]
                },
                "floor_tolerance_m": {
                    "oneOf": [
                        {
                            "type": "number",
                            "minimum": 0
                        },
                        {
                            "type": "string",
                            "pattern": "^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$"
                        }
                    ]
                },
                "floor_axis": {
                    "oneOf": [
                        {
                            "enum": [
                                "x",
                                "y",
                                "z"
                            ]
                        },
                        {
                            "type": "string",
                            "pattern": "^\\$\\{variables\\.[A-Za-z_][A-Za-z0-9_]*\\}$"
                        }
                    ]
                }
            }
        },
        "externalAssetSearchArgs": {
            "type": "object",
            "required": ["query"],
            "additionalProperties": False,
            "properties": {
                "query": {"type": "string", "minLength": 1},
                "providers": {"type": "array", "items": {"type": "string"}},
                "limit": {"type": "integer", "minimum": 1},
            },
        },
        "externalAssetDownloadArgs": {
            "type": "object",
            "required": ["provider", "asset_id"],
            "additionalProperties": False,
            "properties": {
                "provider": {"type": "string", "minLength": 1},
                "asset_id": {"type": "string", "minLength": 1},
                "format_preference": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
        },
        "externalAssetConvertArgs": {
            "type": "object",
            "required": ["manifest_path"],
            "additionalProperties": False,
            "properties": {
                "manifest_path": {"type": "string", "minLength": 1},
                "output_format": {"type": "string", "enum": ["usd"]},
                "timeout_s": {"type": "number", "minimum": 1},
            },
        },
        "officialAssetStatus": {
            "type": "string",
            "enum": [
                "failed",
                "stale",
                "discovered",
                "url_validated",
                "inspect_verified",
                "load_verified",
                "assign_verified",
            ],
        },
        "officialAssetSyncStatusArgs": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "app_profile": {"type": "string", "minLength": 1},
            },
        },
        "officialAssetSearchArgs": {
            "type": "object",
            "required": ["query"],
            "additionalProperties": False,
            "properties": {
                "query": {"type": "string", "minLength": 1},
                "kind": {"type": "string", "enum": ["asset", "material"]},
                "app_profile": {"type": "string", "minLength": 1},
                "provider": {"type": "string", "minLength": 1},
                "min_status": {"$ref": "#/$defs/officialAssetStatus"},
                "allow_stale": {"type": "boolean"},
                "limit": {"type": "integer", "minimum": 1},
            },
        },
        "officialAssetResolveArgs": {
            "type": "object",
            "required": ["name_or_id"],
            "additionalProperties": False,
            "properties": {
                "name_or_id": {"type": "string", "minLength": 1},
                "kind": {"type": "string", "enum": ["asset", "material"]},
                "app_profile": {"type": "string", "minLength": 1},
                "prefer_loadable": {"type": "boolean"},
            },
        },
        "officialAssetGetArgs": {
            "type": "object",
            "required": ["asset_id"],
            "additionalProperties": False,
            "properties": {
                "asset_id": {"type": "string", "minLength": 1},
                "app_profile": {"type": "string", "minLength": 1},
            },
        },
        "officialAssetVerifyArgs": {
            "type": "object",
            "required": ["asset_id"],
            "additionalProperties": False,
            "properties": {
                "asset_id": {"type": "string", "minLength": 1},
                "app_profile": {"type": "string", "minLength": 1},
                "timeout_s": {"type": "number", "minimum": 1},
            },
        },
        "viewportCaptureArgs": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "viewport_name": {"type": "string"},
                "camera_prim_path": {"type": ["string", "null"]},
                "renderer": {"type": "string", "enum": ["rtx", "hydra"]},
                "width": {"type": "integer", "minimum": 1},
                "height": {"type": "integer", "minimum": 1},
                "samples_per_pixel": {"type": "integer", "minimum": 1},
                "settle_frames": {"type": "integer", "minimum": 0},
                "output_format": {"type": "string", "enum": ["png", "jpg"]},
                "transparent_background": {"type": "boolean"},
                "warmup_frames": {"type": "integer", "minimum": 0},
                "return_stats": {"type": "boolean"},
                "output_path": {"type": ["string", "null"], "minLength": 1},
                "overwrite": {"type": "boolean"},
            },
        },
        "viewportFramePrimsArgs": {
            "type": "object",
            "required": ["prim_paths"],
            "additionalProperties": False,
            "properties": {
                "prim_paths": {
                    "type": "array",
                    "minItems": 1,
                    "items": {"type": "string", "minLength": 1},
                },
                "viewport_name": {"type": "string"},
                "camera_path": {"type": ["string", "null"]},
                "include_purposes": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "margin": {"type": "number", "minimum": 0},
                "fov_deg": {"type": "number", "exclusiveMinimum": 0},
                "view_direction": {
                    "type": "array",
                    "minItems": 3,
                    "maxItems": 3,
                    "items": {"type": "number"},
                },
                "up": {
                    "type": "array",
                    "minItems": 3,
                    "maxItems": 3,
                    "items": {"type": "number"},
                },
                "set_camera": {"type": "boolean"},
            },
        },
        "viewportCameraVector3": {
            "oneOf": [
                {"type": "array", "minItems": 3, "maxItems": 3, "items": {"type": "number"}},
                {"type": "string", "pattern": r"^\$\{variables\.[A-Za-z_][A-Za-z0-9_]*\}$"},
            ],
        },
        "viewportSetCameraLookatArgs": {
            "type": "object",
            "required": ["eye", "target"],
            "additionalProperties": False,
            "properties": {
                "eye": {"$ref": "#/$defs/viewportCameraVector3"},
                "target": {"$ref": "#/$defs/viewportCameraVector3"},
                "up": {"$ref": "#/$defs/viewportCameraVector3"},
                "viewport_name": {"type": "string", "minLength": 1},
                "camera_path": {"type": ["string", "null"], "minLength": 1},
            },
        },
        "viewportCaptureAssertArgs": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "viewport_name": {"type": "string"},
                "camera_prim_path": {"type": ["string", "null"]},
                "renderer": {"type": "string", "enum": ["rtx", "hydra"]},
                "width": {"type": "integer", "minimum": 1},
                "height": {"type": "integer", "minimum": 1},
                "samples_per_pixel": {"type": "integer", "minimum": 1},
                "settle_frames": {"type": "integer", "minimum": 0},
                "output_format": {"type": "string", "enum": ["png", "jpg"]},
                "transparent_background": {"type": "boolean"},
                "warmup_frames": {"type": "integer", "minimum": 0},
                "min_mean": {"type": "number", "minimum": 0},
                "min_variance": {"type": "number", "minimum": 0},
                "output_path": {"type": ["string", "null"], "minLength": 1},
                "overwrite": {"type": "boolean"},
            },
        },
        "replicatorReleaseArgs": {
            "type": "object", "additionalProperties": False,
            "properties": {"resource_id": {"type": "string", "minLength": 1},
                           "source_step_id": {"type": "string", "minLength": 1}},
            "oneOf": [{"required": ["resource_id"]}, {"required": ["source_step_id"]}],
        },
        "sensorReleaseAnnotatorsArgs": {
            "type": "object", "required": ["sensor_prim"], "additionalProperties": False,
            "properties": {
                "sensor_prim": {"type": "string", "minLength": 1, "pattern": r"^/|^\$\{variables\."},
                "resource_kind": {"enum": ["camera_annotators", "rtx_lidar"]},
            },
        },
        "sensorLidarPointCloudArgs": {
            "type": "object",
            "required": ["sensor_prim"],
            "additionalProperties": False,
            "properties": {
                "sensor_prim": {"type": "string", "minLength": 1},
                "max_points": {
                    "oneOf": [
                        {"type": "integer", "minimum": 1},
                        {
                            "type": "string",
                            "pattern": (r"^\$\{variables\.[A-Za-z_][A-Za-z0-9_]*\}$"),
                        },
                    ]
                },
                "frames_to_wait": {
                    "oneOf": [
                        {"type": "integer", "minimum": 1},
                        {
                            "type": "string",
                            "pattern": (r"^\$\{variables\.[A-Za-z_][A-Za-z0-9_]*\}$"),
                        },
                    ]
                },
                "min_points": {
                    "oneOf": [
                        {"type": "integer", "minimum": 0},
                        {
                            "type": "string",
                            "pattern": (r"^\$\{variables\.[A-Za-z_][A-Za-z0-9_]*\}$"),
                        },
                    ]
                },
                "fail_on_warning": {"type": "boolean"},
            },
        },
    },
}

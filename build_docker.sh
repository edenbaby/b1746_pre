#!/bin/bash
NAMESPACE="${1:-codebase_b1746_app}"
docker build -t "$NAMESPACE" .
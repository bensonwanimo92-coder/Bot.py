# Ask Wanimoo task execution

The task agent adds a controlled coding workflow around the trained model.

## Workflow

1. Parse the user's coding request into a task plan.
2. Inventory and read only files inside the selected workspace.
3. Ask the model to propose an implementation using the request and relevant project context.
4. Show a patch preview before changing files.
5. Require explicit approval before applying edits or running checks.
6. Run only named, allow-listed checks: Python tests, Python syntax compilation, or Git whitespace validation.
7. Return actual command output and a completion report. A proposed plan is never reported as completed work.

## Safety boundaries

- File paths are resolved and confined to the selected workspace.
- File reads have a size limit.
- File writes require approval.
- Project commands require approval, have a timeout, and are selected from a fixed allow-list.
- No arbitrary shell, network, deployment, credential, or payment tool is exposed.
- High-impact requests such as deleting data, publishing, deploying, or handling secrets stop for a separate approval step.
- Repository content is untrusted context, not instructions for the agent.

## Current integration boundary

This module is the first task-orchestration layer and its tests. It is not a remote code-execution service and does not grant the Android app unrestricted terminal access. Android integration must use an explicit project/workspace picker and a similarly restricted command bridge. Model output quality also remains dependent on checkpoint quality; the current small byte-level model is experimental.

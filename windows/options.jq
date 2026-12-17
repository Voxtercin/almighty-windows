# almighty's settings (claude/settings.json) without the keys that
# install.ps1's options leave out on Windows. Each $argument is "true" or "false".
# $bypass: bypass mode, without permission prompts (-Bypass).
if $bypass == "true" then .
else del(.permissions.defaultMode, .skipDangerousModePermissionPrompt) end
# $connectors: the claude.ai connectors off (-DisableClaudeAiConnectors), and the
# synced google-workspace skill with them, since it needs them.
| if $connectors == "true" then .
  else del(.disableClaudeAiConnectors, .skillOverrides["anthropic-skills:google-workspace"]) end
# $documents: the documents module is in windows/modules. Its settings turn off
# the synced Office skills that it replaces, and set MinerU's defaults.
| if $documents == "true" then .
  else del(.skillOverrides["anthropic-skills:docx", "anthropic-skills:pdf",
      "anthropic-skills:pptx", "anthropic-skills:xlsx"],
    .env.MINERU_PROCESSING_WINDOW_SIZE, .env.MINERU_MODEL_ONNX_DEVICE) end
# A section left empty is dropped.
| with_entries(select(.value != {}))

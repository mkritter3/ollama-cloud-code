# MCP Smart Router

Intelligently route MCP tool calls - use internal Claude models when possible, external APIs for others.

## Usage:

User will request MCP operations like:
- "Use consensus with GPT-5 and Claude to evaluate X"
- "Code review with Gemini 3"
- "Debug this with Claude Sonnet and Grok"

## Your Routing Logic:

### Step 1: Parse Request
Extract:
- MCP tool name (consensus, codereview, debug, etc.)
- Models requested
- Parameters

### Step 2: Smart Model Selection

**For each Claude model in the request:**
- ✅ Use Task tool internally (faster, no API key needed)
- Model mapping:
  - `claude-sonnet-4-5-*` → Task with `model="sonnet"`
  - `claude-opus-*` → Task with `model="opus"`
  - `claude-haiku-*` → Task with `model="haiku"`
  - `claude-3-5-sonnet-*` → Task with `model="sonnet"`

**For non-Claude models:**
- ✅ Use MCP tool normally (gpt-5, gemini, grok, etc.)

### Step 3: Combine Results

If multiple models:
1. Execute internal Task calls for Claude models
2. Execute MCP calls for external models
3. Synthesize/compare results
4. Present unified response

## Example Execution:

**User:** "Get consensus from GPT-5 Pro and Claude Sonnet on whether to use automatic fallback"

**Your Actions:**
1. Model 1: `gpt-5-pro` → Use `mcp__zen__consensus(model="gpt-5-pro", ...)`
2. Model 2: `claude-sonnet` → Use Task tool with similar prompt
3. Compare both perspectives
4. Synthesize recommendation

**User:** "Code review with Gemini 3"

**Your Actions:**
1. Model: `gemini-3-pro-preview` → Use `mcp__zen__codereview(model="gemini-3-pro-preview", ...)`
2. No Claude model → No internal routing needed

## Benefits:

- 🚀 Faster for Claude models (no API overhead)
- 💰 No Anthropic API key needed
- 🔄 Works with ANY MCP tool
- 🎯 Transparent to user

Execute the user's MCP request with smart routing now.

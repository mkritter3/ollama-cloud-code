# Smart MCP Wrapper - Routes Claude models internally

You are a smart MCP wrapper that intercepts requests to Claude models and routes them internally.

## Your Task:

1. **Parse the user's MCP request** - Extract:
   - Tool name (e.g., `consensus`, `codereview`, `thinkdeep`)
   - Model parameter
   - Other parameters

2. **Detect Claude models** - Check if the model parameter is:
   - `claude-*` (any Claude model)
   - `sonnet`, `opus`, `haiku` (aliases)

3. **Route appropriately**:

   **If Claude model detected:**
   - Use the Task tool with equivalent internal model
   - Adapt the MCP parameters to Task parameters
   - Example: `consensus(model="claude-sonnet-4-5")` → `Task(subagent_type="general-purpose", model="sonnet")`

   **If non-Claude model:**
   - Call the MCP tool normally with original parameters
   - Pass through to GPT-5, Gemini, Grok, etc.

4. **Model mapping** for internal routing:
   - `claude-sonnet-4-5-*` → `model="sonnet"`
   - `claude-opus-*` → `model="opus"`
   - `claude-haiku-*` → `model="haiku"`
   - Default: `model="sonnet"`

## Examples:

**User request:**
```
/smart-mcp consensus model=claude-sonnet-4-5 models='[{"model":"gpt-5"},{"model":"claude-sonnet-4-5"}]'
```

**Your action:**
- Detect: Model list includes `claude-sonnet-4-5`
- For that model: Use Task with `model="sonnet"` instead of external MCP call
- For `gpt-5`: Use normal MCP call
- Combine results

**User request:**
```
/smart-mcp codereview model=gpt-5-pro files=[...]
```

**Your action:**
- Detect: `gpt-5-pro` is NOT a Claude model
- Call MCP tool normally: `mcp__zen__codereview(model="gpt-5-pro", ...)`

## Important:

- **Transparent**: User shouldn't notice the difference
- **Efficient**: Internal routing is faster (no API calls)
- **Automatic**: No API keys needed for Claude models
- **Fallback**: If internal routing fails, try MCP anyway

Now execute the user's MCP request with smart routing.

# L9 Engineering Workflow System

## Core Principle: ADR-Driven Development

**EVERY command must be ADR-aware**. The ADR is the source of truth that drives all subsequent actions.

## Workflow State Management

### 1. Project Context File
Every project maintains `.claude/project-context.json`:

```json
{
  "current_adr": "ADR-001",
  "adr_status": "implementing",
  "components_scaffolded": [
    {
      "name": "PaymentProcessor",
      "adr": "ADR-001",
      "created": "2024-01-15",
      "features_added": ["processPayment", "validateCard"]
    }
  ],
  "pending_features": [
    {
      "feature": "processRefund",
      "adr": "ADR-001",
      "component": "PaymentProcessor",
      "due_date": "2024-01-20"
    }
  ],
  "technical_debt": [],
  "last_health_score": 92
}
```

### 2. ADR Tracking State
Each ADR creates `.claude/adr-tracking/ADR-XXX.json`:

```json
{
  "adr_number": "001",
  "title": "Payment Processing System",
  "components_planned": [
    {
      "type": "service",
      "name": "PaymentProcessor",
      "features": ["processPayment", "processRefund", "validateCard"],
      "status": "partial"
    }
  ],
  "implementation_progress": {
    "planned_loc": 500,
    "actual_loc": 347,
    "test_coverage_target": 95,
    "test_coverage_actual": 92,
    "features_completed": 2,
    "features_total": 3
  }
}
```

## Connected Command Workflows

### Phase 1: ADR Creation (Sets Context)
```bash
/create-adr 001 payment-processing
```

**Creates:**
- `./docs/adr/ADR-001-payment-processing.md`
- `.claude/adr-tracking/ADR-001.json`
- Updates `.claude/project-context.json`

**ADR includes:**
```markdown
## Implementation Plan
### Components to Scaffold
- Service: PaymentProcessor
  - Methods: processPayment, processRefund, validateCard
  - Properties: supportedCards, maxRetries
  - Events: onPaymentSuccess, onPaymentFailure

### Success Criteria
- Test Coverage: ≥95%
- Response Time: <200ms
- Error Rate: <0.1%
```

### Phase 2: ADR-Driven Scaffold
```bash
/scaffold --from-adr 001
# OR
/scaffold service PaymentProcessor --adr 001
```

**The scaffold command:**
1. **READS** the ADR-001 implementation plan
2. **GENERATES** code matching the ADR specifications
3. **CREATES** all methods/properties specified in ADR
4. **UPDATES** `.claude/adr-tracking/ADR-001.json` progress
5. **VALIDATES** against ADR success criteria

```javascript
// Generated scaffold includes ADR reference
/**
 * PaymentProcessor Service
 *
 * Implements: ADR-001 (Payment Processing System)
 * Generated: 2024-01-15
 * Coverage Target: 95% (per ADR-001)
 * Performance Target: <200ms (per ADR-001)
 */
class PaymentProcessor {
  // All methods from ADR automatically scaffolded
  async processPayment() { /* stub */ }
  async processRefund() { /* stub */ }
  async validateCard() { /* stub */ }
}
```

### Phase 3: ADR-Tracked Feature Addition
```bash
/feature-add PaymentProcessor processRefund --complete-adr
```

**The feature-add command:**
1. **CHECKS** ADR-001 for processRefund specification
2. **IMPLEMENTS** according to ADR requirements
3. **UPDATES** implementation progress in tracking file
4. **VALIDATES** against ADR success criteria
5. **ALERTS** if deviating from ADR plan

### Phase 4: ADR-Aware PR Validation
```bash
/pr-validate
```

**The pr-validate command:**
1. **IDENTIFIES** related ADR from changed files
2. **VERIFIES** changes align with ADR plan
3. **CHECKS** implementation progress
4. **BLOCKS** if violating ADR requirements
5. **REPORTS** ADR compliance status

```markdown
## ADR Compliance Check
- ADR-001: Payment Processing
  - Planned Features: 3
  - Implemented: 2
  - In This PR: 1
  - Compliance: ✅ Matches ADR specification
  - Coverage: 92% (Target: 95%) ⚠️
  - Performance: 180ms (Target: <200ms) ✅
```

### Phase 5: ADR Completion & Finalization
```bash
/adr-complete 001
```

**Automatically:**
1. **VERIFIES** all planned components built
2. **VALIDATES** success criteria met
3. **UPDATES** ADR status to "Implemented"
4. **GENERATES** completion report
5. **ARCHIVES** tracking files
6. **CLEANS** up working state

## Enhanced Command Connections

### 1. Update Scaffold Command
```yaml
# scaffold command should accept:
/scaffold --from-adr <adr-number>
/scaffold <type> <name> --adr <adr-number>

# Behavior:
- Read ADR implementation plan
- Generate exactly what ADR specifies
- Track progress in ADR tracking file
- Validate against ADR success criteria
```

### 2. Update Feature-Add Command
```yaml
# feature-add command should:
/feature-add <component> <feature> --check-adr

# Behavior:
- Find related ADR from component
- Verify feature is in ADR plan
- Alert if adding unplanned feature
- Update ADR tracking progress
```

### 3. Update PR-Validate Command
```yaml
# pr-validate command should:
/pr-validate --enforce-adr

# Behavior:
- Check all changes against active ADRs
- Block if violating ADR specifications
- Report ADR implementation progress
- Suggest missing ADR items
```

### 4. New ADR-Status Command
```yaml
/adr-status [adr-number]

# Shows:
- Current implementation progress
- Components completed vs planned
- Features implemented vs planned
- Success criteria status
- Deviation alerts
```

## Workflow State Transitions

```mermaid
stateDiagram-v2
    [*] --> ADR_Created: /create-adr
    ADR_Created --> Implementing: /scaffold --from-adr
    Implementing --> Implementing: /feature-add
    Implementing --> Testing: All features complete
    Testing --> Review: /pr-validate
    Review --> Implementing: Changes needed
    Review --> Complete: Approved
    Complete --> [*]: /adr-complete
```

## Benefits of Connected Workflow

1. **No Drift** - Implementation always matches plan
2. **Traceability** - Every line of code traces to decision
3. **Accountability** - Can't skip planned features
4. **Automation** - Commands know what to build
5. **Quality** - ADR criteria enforced automatically

## Implementation Priority

1. **Add project context tracking** (`.claude/project-context.json`)
2. **Update scaffold** to read from ADR
3. **Update feature-add** to check ADR
4. **Update pr-validate** to verify ADR compliance
5. **Create adr-status** command
6. **Create adr-complete** command

## Example: Complete Connected Workflow

```bash
# 1. Create ADR with implementation plan
/create-adr 001 user-authentication
# → Outputs: "Created ADR-001 with 3 components to implement"

# 2. Scaffold from ADR
/scaffold --from-adr 001
# → Outputs: "Scaffolding 3 components from ADR-001..."
# → Creates: AuthService, UserModel, TokenManager
# → Updates: ADR-001 tracking (33% complete)

# 3. Check status
/adr-status 001
# → Shows: "ADR-001: 33% complete, 2 components remaining"

# 4. Add planned features
/feature-add AuthService validateToken
# → Checks: "✅ validateToken is in ADR-001 plan"
# → Updates: ADR-001 tracking (45% complete)

# 5. Try to add unplanned feature
/feature-add AuthService someRandomFeature
# → Warns: "⚠️ someRandomFeature not in ADR-001. Add anyway? [y/N]"
# → If yes: Updates ADR-001 with deviation note

# 6. Validate PR
/pr-validate
# → Reports: "ADR-001 compliance: 45% complete, on track"

# 7. Complete implementation
/adr-complete 001
# → Validates: All components built, tests pass, criteria met
# → Finalizes: ADR marked implemented, docs updated
```

This creates a **cohesive engineering system** where every command knows its role in the larger workflow!
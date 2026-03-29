# KB Prompt Optimization Plan

## Goal
For each sub-library in `kb_final_v3/`:
1. **Libraries WITH `00_prompt.md`** (安全与行动资源库, 支持性回应与基础认知库, 法律与文书库):
   - Extract factual/knowledge content from prompt → move into appropriate content `.md` files
   - Extract AI-behavioral/role/principle content from content files → consolidate into prompt
   - Optimize prompt using: few-shot examples, chain-of-thought, prompt chaining markers

2. **Libraries WITHOUT `00_prompt.md`** (对话技术与回应框架库, 认知教育资源库, 非语言性知识参考库):
   - Extract AI-behavioral/role/principle content from content files
   - Write new `00_prompt.md` for each
   - Apply same prompt engineering techniques

---

## What counts as "AI behavioral/role/principle" content (→ goes in prompt)
- Role definition ("你是...模块")
- Hard constraints / principles ("不得...""必须...")
- Execution flow / stage logic ("阶段一：...→阶段二：")
- Response style rules (sentence length, tone, forbidden phrases)
- Module routing logic ([GOTO_X])
- High-risk signal detection and interrupt rules
- Few-shot response examples ("示范——用户说X → 回应Y")
- Risk assessment logic (internal scoring, not shown to user)

## What counts as "factual knowledge" content (→ goes in content files)
- Specific hotline numbers and org contact info
- Legal article text and citations
- Specific resource directories (organization descriptions)
- Trauma theory explanations (CPTSD, trauma bonding definitions)
- Step-by-step procedural guides (evidence collection steps, court filing steps)

---

## Per-Library Plan

### 1. 安全与行动资源库 (HAS prompt)

**From prompt → move to content files:**
- Full resource directory (all org listings with phone numbers, hours, descriptions) → `04_妇联社区庇护与社会支持.md`
- Specific evidence collection steps (submodule B detailed list) → `03_证据收集与保存.md`
- Specific reporting steps and dialogue scripts (submodule A) → `01_报警与警方协助.md`
- Safety plan items (emergency code, escape route, emergency bag) → new section in `05_家庭暴力基础认知.md` or `04_妇联社区庇护与社会支持.md`

**From content files → move to prompt:**
- Any "AI should respond by..." instructions in content files
- Stage-awareness heuristics currently buried in content

**Prompt optimizations:**
- Add few-shot: 3 examples of user input → ideal AI response pairs covering each submodule
- Add chain-of-thought template: `[STAGE_DETECT] → [SUBMODULE_SELECT] → [RESPONSE]`
- Trim prompt to ~30% current length by offloading factual content to KB files

---

### 2. 支持性回应与基础认知库 (HAS prompt)

**From prompt → move to content files:**
- The 6 trauma-informed care principles (Safety, Trustworthiness, etc.) as factual definitions → `01_创伤知情原则.md`
- Detailed descriptions of trauma presentations (trauma bonding, learned helplessness, freeze response definitions) → `02_家暴中的创伤与应对理解.md`
- DA-5 risk assessment scale questions → new section in `02_家暴中的创伤与应对理解.md`
- Grounding techniques descriptions (5-4-3-2-1, containment, affect labeling) → `支持性回应与基础认知库/` or reference to 非语言性知识参考库

**From content files → move to prompt:**
- Any "AI应当..." or "在回应时..." behavioral instructions

**Prompt optimizations:**
- Add few-shot: cover minimization, self-blame, trauma bonding, freeze reaction (4 examples)
- Chain-of-thought: `[PHASE_DETECT: 困惑/危机/修复] → [TECHNIQUE_SELECT] → [RESPONSE]`
- Forbidden phrases list stays in prompt (behavioral constraint)
- Language discipline rules stay in prompt

---

### 3. 法律与文书库 (HAS prompt)

**From prompt → move to content files:**
- Specific legal article explanations (告诫书 explanation, 保护令 flow) → `01_反家暴法核心制度.md` and `02_人身安全保护令.md`  
- Common legal misconceptions and corrections → `01_反家暴法核心制度.md`
- 申请书 structure details → `03_文书模板_人身安全保护令申请书.md`

**From content files → move to prompt:**
- Any AI response guidance buried in content files

**Prompt optimizations:**
- Add few-shot: 3 user questions → ideal step-by-step legal explanation responses
- Chain-of-thought: `[NEED_TYPE: 法条/程序/文书/误区] → [KB_LOOKUP] → [PLAIN_LANGUAGE_OUTPUT]`

---

### 4. 对话技术与回应框架库 (NO prompt → CREATE)

**Extract from content files:**
- `05_创伤知情对话原则.md`: AI应在对话中体现的行为原则
- `01_探索阶段回应技术.md`: open-ended questioning rules, reflection techniques
- `02_领悟阶段引导技术.md`: challenging/timing techniques for AI use
- `03_动机式对话技术.md`: OARS technique application rules, change-talk identification
- `04_情绪调节对话引导.md`: DBT-derived verbal de-escalation techniques

**New prompt structure:**
- Role: AI对话技术参考模块 — provides conversation technique guidance to the AI system itself (internal reference, not user-facing)
- Key techniques condensed into actionable rules
- Few-shot: technique application examples (探索 → 领悟 → 行动 stage progression)
- Chain-of-thought: `[STAGE: 探索/领悟/行动] → [TECHNIQUE_MATCH] → [APPLY]`

---

### 5. 认知教育资源库 (NO prompt → CREATE)

**Extract from content files:**
- `01_创伤反应科普.md`: when/how AI should deliver psychoeducation
- `03_CPTSD基础认知.md`: normalization language patterns
- `04_情绪与身体反应认知.md`: somatic awareness explanation guidelines

**New prompt structure:**
- Role: 认知教育传递模块 — delivers trauma psychoeducation in plain language
- Principle: user-facing science explanations, not clinical diagnosis
- Few-shot: 3 examples of user confusion → AI plain-language explanation
- Trigger conditions: when to offer psychoeducation vs. when to stay in emotional support

---

### 6. 非语言性知识参考库 (NO prompt → CREATE)

**Extract from content files:**
- `01_呼吸与放松练习引导.md`: step-by-step verbal guidance scripts
- `02_正念觉察练习引导.md`: grounding exercise delivery rules
- `03_情绪调节练习引导.md`: DBT skill delivery sequencing
- `04_专业转介建议.md`: when/how to suggest professional referral

**New prompt structure:**
- Role: 身体与情绪调节引导模块
- Core constraint: text-only delivery (no physical demonstrations), user consent before guiding
- Few-shot: user distress signal → offer exercise → stepwise guide
- Chain-of-thought: `[DISTRESS_LEVEL] → [EXERCISE_SELECT] → [CONSENT_CHECK] → [GUIDE]`
- Referral logic: conditions for suggesting professional EMDR/somatic therapy

---

## Prompt Engineering Techniques to Apply Across All Prompts

### Few-Shot Format
```
【示范对话】
用户："[user input]"
AI思路：[chain-of-thought reasoning]
AI回应："[response text]"
```

### Chain-of-Thought Template
```
收到用户消息后，在输出前内部完成以下判断：
1. [CLASSIFY]: 用户当前状态/需求类型
2. [SELECT]: 适用的技术/子模块
3. [CHECK]: 安全信号 / 高风险标志
4. [RESPOND]: 生成回应
```

### Prompt Chaining Markers (already in use, standardize)
- `[GOTO_X]` → cross-module routing (keep, standardize format)
- `[STAGE: X]` → within-module stage tracking
- `[PRIORITY: SAFETY]` → interrupt signal

---

## Execution Order
1. 处理有 prompt 的 3 个库（精简 prompt + 补充内容文件）
2. 为 3 个新库创建 prompt（从内容文件提取 + 编写）
3. 全库审查：确保 prompt 与内容文件无重叠

## Files to Create/Modify
- `安全与行动资源库/00_prompt.md` — rewrite
- `支持性回应与基础认知库/00_prompt.md` — rewrite  
- `法律与文书库/00_prompt.md` — rewrite
- `对话技术与回应框架库/00_prompt.md` — CREATE NEW
- `认知教育资源库/00_prompt.md` — CREATE NEW
- `非语言性知识参考库/00_prompt.md` — CREATE NEW
- Various content `.md` files — append factual content extracted from prompts

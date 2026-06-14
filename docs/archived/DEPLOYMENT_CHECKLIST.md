# Anti-Hallucination Architecture - Deployment Checklist

## ✅ Implementation Phase (COMPLETE)

- [x] Create query_classifier.py
- [x] Create tool_enforcer.py
- [x] Create response_validator.py
- [x] Create test suite
- [x] Integrate into react_agent.py
- [x] Enhance clarity_v6.py system prompt
- [x] Update tools/base.py for attribution
- [x] Add feature flags for rollback
- [x] All tests passing (14/14)

---

## 📋 Pre-Deployment Checklist

### Testing (Week 1)
- [ ] Run test suite: `python agent/test_anti_hallucination.py`
- [ ] Manual QA with 20 diverse queries
- [ ] Test all 6 query types (DATA, HISTORICAL, CALCULATION, SETUP, NEWS, CASUAL)
- [ ] Verify tool enforcement works (check logs)
- [ ] Verify response validation works (check logs)
- [ ] Test rollback flags work correctly

### Queries to Test Manually
```
1. "What's NIFTY at?" (DATA_QUERY)
2. "Last 12 RBI meetings?" (HISTORICAL_QUERY)
3. "What are odds for VWAP bounce?" (CALCULATION_QUERY)
4. "Should I buy 25000 CE?" (SETUP_QUERY)
5. "Latest RBI news?" (NEWS_QUERY)
6. "What is VWAP?" (CASUAL)
7. "NIFTY price now?" (DATA_QUERY variant)
8. "Win rate for morning dip?" (CALCULATION_QUERY variant)
9. "Has NIFTY crossed 25500 before?" (HISTORICAL_QUERY variant)
10. "Best entry for long position?" (SETUP_QUERY variant)
```

### Expected Behavior
- [ ] DATA queries MUST call get_market_data
- [ ] HISTORICAL queries MUST call get_historical_context or web_search
- [ ] CALCULATION queries MUST call calculate_probability
- [ ] SETUP queries MUST call all 3 tools (detect_setup → calculate_probability → calculate_risk)
- [ ] No fabricated prices, sample sizes, or win rates
- [ ] All numbers have attribution (source_tool, timestamp)

---

## 🚀 Staging Deployment (Week 2)

### Pre-Deployment
- [ ] Backup current production code
- [ ] Set environment variables (if needed)
- [ ] Verify all feature flags default to `true`
- [ ] Check API keys are configured

### Deployment Steps
```bash
cd /Users/spoorthiv/Desktop/Clarity

# 1. Verify tests pass
cd backend
python agent/test_anti_hallucination.py

# 2. Commit changes
git add backend/agent/query_classifier.py
git add backend/agent/tool_enforcer.py
git add backend/agent/response_validator.py
git add backend/agent/test_anti_hallucination.py
git add backend/agent/react_agent.py
git add backend/agent/clarity_v6.py
git add backend/agent/tools/base.py
git commit -m "Add 3-layer anti-hallucination architecture"

# 3. Deploy to staging
# (Your deployment process here)

# 4. Monitor logs
tail -f logs/clarity-agent.log | grep -E "enforcement|validation|classified"
```

### Staging Tests
- [ ] Test 50+ queries across all types
- [ ] Monitor enforcement logs for failures
- [ ] Monitor validation logs for violations
- [ ] Check for false positives (refused valid queries)
- [ ] Measure latency (should be <3s P95)
- [ ] Test rollback flags

### Metrics to Track
```bash
# Tool call rate for DATA queries (should be >95%)
grep "DATA_QUERY" logs/clarity-agent.log | grep -c "get_market_data"

# Enforcement failures (should be low)
grep "Tool enforcement failed" logs/clarity-agent.log | wc -l

# Validation failures (hallucinations caught)
grep "Response validation failed" logs/clarity-agent.log | wc -l
```

---

## 🌐 Production Deployment (Week 3)

### Phase 1: 10% Traffic
- [ ] Deploy to 10% of users
- [ ] Monitor for 24 hours
- [ ] Check metrics:
  - [ ] Hallucination rate <5%
  - [ ] Tool call rate >90%
  - [ ] Latency P95 <3s
  - [ ] No critical errors
- [ ] Review user feedback

### Phase 2: 50% Traffic
- [ ] If Phase 1 successful, expand to 50%
- [ ] Monitor for 48 hours
- [ ] Check metrics:
  - [ ] Hallucination rate <3%
  - [ ] Tool call rate >95%
  - [ ] User satisfaction maintained

### Phase 3: 100% Traffic
- [ ] If Phase 2 successful, deploy to all users
- [ ] Continue monitoring daily
- [ ] Target achieved: <3% hallucination rate

---

## 🔧 Rollback Procedures

### Quick Rollback (Disable via Flags)

**Option 1: Disable Response Validation**
```bash
# If false positives are high
export ENABLE_RESPONSE_VALIDATION=false
# OR add to .env file
```

**Option 2: Disable Tool Enforcement**
```bash
# If timeouts are occurring
export ENABLE_TOOL_ENFORCEMENT=false
```

**Option 3: Disable Query Classification**
```bash
# If classification is incorrect
export ENABLE_QUERY_CLASSIFICATION=false
```

### Full Rollback (Code Revert)
```bash
# Revert to previous version
git log --oneline | head -10  # Find commit before anti-hallucination
git revert <commit-hash>
# OR
git reset --hard <previous-commit>
```

---

## 📊 Success Metrics

### Target Metrics (1 Month)
| Metric | Current | Target |
|--------|---------|--------|
| Hallucination Rate | ~15% | <3% |
| Tool Call Rate (DATA) | ~60% | >95% |
| Response Latency P95 | ~2s | <3s |
| False Positive Rate | N/A | <5% |

### How to Measure

**Hallucination Rate**:
- Manual review: 100 responses/day for 1 week
- Count fabricated data (prices, sample sizes, patterns)
- Rate = (hallucinations / total responses) × 100

**Tool Call Rate**:
```bash
# For DATA queries
total_data_queries=$(grep "DATA_QUERY" logs/clarity-agent.log | wc -l)
tool_calls=$(grep "get_market_data" logs/clarity-agent.log | wc -l)
echo "Tool call rate: $(($tool_calls * 100 / $total_data_queries))%"
```

**Latency**:
- Monitor backend response times
- P95 should be <3s

---

## 🐛 Troubleshooting

### Issue: High False Positive Rate

**Symptoms**: Valid queries being refused or cleaned

**Fix**:
1. Check validation logs: `grep "validation failed" logs/clarity-agent.log`
2. Adjust patterns in `response_validator.py`
3. Or temporarily disable: `ENABLE_RESPONSE_VALIDATION=false`

### Issue: Tool Enforcement Timeouts

**Symptoms**: Queries taking too long, timeout errors

**Fix**:
1. Check retry count in `tool_enforcer.py` (line 16)
2. Reduce max_retries from 2 to 1
3. Or temporarily disable: `ENABLE_TOOL_ENFORCEMENT=false`

### Issue: Incorrect Query Classification

**Symptoms**: Wrong query type detected, wrong tools required

**Fix**:
1. Review classification rules in `query_classifier.py` (lines 41-81)
2. Adjust keyword weights or add new patterns
3. Run tests: `python agent/test_anti_hallucination.py`

---

## 📁 File Reference

```
Created:
- backend/agent/query_classifier.py
- backend/agent/tool_enforcer.py
- backend/agent/response_validator.py
- backend/agent/test_anti_hallucination.py
- ANTI_HALLUCINATION_IMPLEMENTATION.md
- IMPLEMENTATION_SUMMARY.md
- DEPLOYMENT_CHECKLIST.md (this file)

Modified:
- backend/agent/react_agent.py
- backend/agent/clarity_v6.py
- backend/agent/tools/base.py
```

---

## 📞 Support Contacts

- **Technical Documentation**: `/ANTI_HALLUCINATION_IMPLEMENTATION.md`
- **Quick Reference**: `/IMPLEMENTATION_SUMMARY.md`
- **Test Suite**: `python agent/test_anti_hallucination.py`
- **Logs**: `/backend/logs/clarity-agent.log`

---

**Last Updated**: 2025-02-17
**Status**: ✅ Ready for staging deployment

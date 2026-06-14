#!/bin/bash
# Clarity Test Execution Script
# Runs all tests and provides a summary

echo ""
echo "========================================================================"
echo "                    CLARITY TEST EXECUTION SUITE"
echo "========================================================================"
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Counters
PASSED=0
FAILED=0

# Test function
run_test() {
    local name=$1
    local command=$2
    
    echo -e "${BLUE}Testing: $name${NC}"
    echo "Command: $command"
    echo ""
    
    if eval "$command"; then
        echo -e "${GREEN}✓ $name PASSED${NC}\n"
        ((PASSED++))
    else
        echo -e "${RED}✗ $name FAILED${NC}\n"
        ((FAILED++))
    fi
}

# Change to backend directory
cd /Users/spoorthiv/Desktop/Clarity/backend

# Test 1: Quick Verify
run_test "Quick Configuration Verify" \
    "python quick_verify.py"

# Test 2: Comprehensive Config Tests
run_test "Comprehensive Configuration Tests" \
    "python test_config_and_services.py 2>&1 | tail -20"

# Test 3: Check if agent can be imported
run_test "Agent Import Test" \
    "python -c \"from agent.react_agent import ClarityAgent; print('✓ Agent imported successfully')\""

# Summary
echo ""
echo "========================================================================"
echo "                            TEST SUMMARY"
echo "========================================================================"
echo ""
echo -e "${GREEN}Passed: $PASSED${NC}"
echo -e "${RED}Failed: $FAILED${NC}"
echo ""

if [ $FAILED -eq 0 ]; then
    echo -e "${GREEN}All tests passed! ✓${NC}"
    echo ""
    echo "Next steps:"
    echo "1. Start backend: python main.py"
    echo "2. In another terminal: python test_agents_comprehensive.py"
    echo "3. Test use cases: python test_use_cases.py"
else
    echo -e "${RED}Some tests failed. Please review above.${NC}"
fi

echo ""

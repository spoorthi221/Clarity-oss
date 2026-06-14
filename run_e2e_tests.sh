#!/bin/bash

# Clarity E2E Test Runner
# Comprehensive end-to-end test suite execution script
# 30 test cases across all features
#
# Usage:
#   bash run_e2e_tests.sh           # Run tests (backend must be running)
#   bash run_e2e_tests.sh --with-backend   # Start backend, run tests, then stop backend

set -e

PROJECT_ROOT="/Users/spoorthiv/Desktop/Clarity"
BACKEND_DIR="$PROJECT_ROOT/backend"
TEST_FILE="test_e2e_comprehensive.py"
LOG_DIR="/tmp/clarity_e2e_tests"
AUTO_START_BACKEND=false
[ "$1" = "--with-backend" ] && AUTO_START_BACKEND=true

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# ============================================================================
# Helper Functions
# ============================================================================

print_header() {
    echo ""
    echo -e "${BLUE}================================================================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}================================================================================${NC}"
    echo ""
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ $1${NC}"
}

# ============================================================================
# Pre-flight Checks
# ============================================================================

check_prerequisites() {
    print_header "PRE-FLIGHT CHECKS"
    
    # Check Python
    if ! command -v python3 &> /dev/null; then
        print_error "Python 3 not found"
        exit 1
    fi
    print_success "Python 3 found: $(python3 --version)"
    
    # Check if backend directory exists
    if [ ! -d "$BACKEND_DIR" ]; then
        print_error "Backend directory not found: $BACKEND_DIR"
        exit 1
    fi
    print_success "Backend directory found"
    
    # Check if test file exists
    if [ ! -f "$BACKEND_DIR/$TEST_FILE" ]; then
        print_error "Test file not found: $BACKEND_DIR/$TEST_FILE"
        exit 1
    fi
    print_success "Test file found"
    
    # Check if backend is running (or start it if --with-backend)
    print_info "Checking if backend is running on http://localhost:8000..."
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        print_success "Backend is running ✓"
    elif [ "$AUTO_START_BACKEND" = true ]; then
        print_info "Starting backend in background (--with-backend)..."
        cd "$BACKEND_DIR"
        python3 main.py &
        BACKEND_PID=$!
        echo "$BACKEND_PID" > "$LOG_DIR/backend_pid.$$"
        cd "$PROJECT_ROOT"
        for i in {1..30}; do
            sleep 2
            if curl -s http://localhost:8000/health > /dev/null 2>&1; then
                print_success "Backend started (PID $BACKEND_PID) ✓"
                break
            fi
            [ $i -eq 30 ] && { print_error "Backend failed to start in 60s"; kill $BACKEND_PID 2>/dev/null; exit 1; }
        done
    else
        print_warning "Backend is not running"
        print_info "To start backend, run: cd $BACKEND_DIR && python main.py"
        print_info "Or run this script with: bash run_e2e_tests.sh --with-backend"
        read -p "Continue anyway? (y/n) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
    
    # Check required Python packages
    print_info "Checking Python dependencies..."
    python3 -c "import requests" 2>/dev/null || {
        print_warning "requests package not found"
        print_info "Installing requests..."
        pip install requests
    }
    print_success "Python dependencies OK"
}

# ============================================================================
# Setup & Initialization
# ============================================================================

setup_test_environment() {
    print_header "SETTING UP TEST ENVIRONMENT"
    
    # Create log directory
    mkdir -p "$LOG_DIR"
    print_success "Log directory created: $LOG_DIR"
    
    # Change to backend directory
    cd "$BACKEND_DIR"
    print_success "Working directory: $(pwd)"
}

# ============================================================================
# Test Execution
# ============================================================================

run_tests() {
    print_header "RUNNING 30 E2E TESTS"
    
    local test_log="$LOG_DIR/e2e_test_$(date +%Y%m%d_%H%M%S).log"
    local results_file="$BACKEND_DIR/e2e_test_results.json"
    
    print_info "Test log: $test_log"
    print_info "Starting test execution..."
    echo ""
    
    # Run the test suite
    if python3 "$TEST_FILE" 2>&1 | tee "$test_log"; then
        print_success "Tests completed successfully"
        return 0
    else
        print_error "Tests failed with exit code: $?"
        return 1
    fi
}

# ============================================================================
# Results Analysis
# ============================================================================

analyze_results() {
    print_header "ANALYZING TEST RESULTS"
    
    local results_file="$BACKEND_DIR/e2e_test_results.json"
    
    if [ ! -f "$results_file" ]; then
        print_warning "Results file not found: $results_file"
        return 1
    fi
    
    # Extract summary using Python
    python3 << 'EOF'
import json
import sys

try:
    with open("e2e_test_results.json", "r") as f:
        data = json.load(f)
    
    summary = data["summary"]
    print("\n" + "="*80)
    print("TEST EXECUTION SUMMARY")
    print("="*80)
    print(f"Total Tests:    {summary['total_tests']}")
    print(f"Passed:         {summary['passed']} ✓")
    print(f"Failed:         {summary['failed']} ✗")
    print(f"Success Rate:   {summary['success_rate']:.1f}%")
    print("="*80)
    
    print("\nCATEGORY BREAKDOWN:")
    print("-"*80)
    for category, stats in sorted(summary.get("categories", {}).items()):
        rate = (stats["pass"] / stats["total"] * 100) if stats["total"] > 0 else 0
        print(f"{category:20s}: {stats['pass']:2d}/{stats['total']:2d} ({rate:5.1f}%)")
    
    # Determine overall status
    success_rate = summary["success_rate"]
    if success_rate >= 90:
        print("\n" + "="*80)
        print("✓ OVERALL STATUS: EXCELLENT - Ready for deployment")
        print("="*80)
        exit(0)
    elif success_rate >= 80:
        print("\n" + "="*80)
        print("✓ OVERALL STATUS: GOOD - Minor issues to address")
        print("="*80)
        exit(0)
    elif success_rate >= 70:
        print("\n" + "="*80)
        print("⚠ OVERALL STATUS: FAIR - Significant issues need fixing")
        print("="*80)
        exit(1)
    else:
        print("\n" + "="*80)
        print("✗ OVERALL STATUS: POOR - Major issues, deployment not recommended")
        print("="*80)
        exit(1)
        
except Exception as e:
    print(f"Error analyzing results: {e}")
    exit(1)
EOF
}

# ============================================================================
# Reporting
# ============================================================================

generate_report() {
    print_header "GENERATING TEST REPORT"
    
    local results_file="$BACKEND_DIR/e2e_test_results.json"
    local report_file="$LOG_DIR/e2e_test_report_$(date +%Y%m%d_%H%M%S).html"
    
    if [ ! -f "$results_file" ]; then
        print_warning "Results file not found"
        return 1
    fi
    
    # Generate HTML report
    python3 << EOF
import json
from datetime import datetime

with open("$results_file", "r") as f:
    data = json.load(f)

summary = data["summary"]
results = data["results"]

html = '''<!DOCTYPE html>
<html>
<head>
    <title>Clarity E2E Test Report</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }
        .header { background: #2c3e50; color: white; padding: 20px; border-radius: 5px; }
        .summary { background: white; padding: 20px; margin: 20px 0; border-radius: 5px; }
        .stat { display: inline-block; margin: 10px 20px; }
        .stat-value { font-size: 2em; font-weight: bold; }
        .stat-label { color: #666; }
        .pass { color: green; }
        .fail { color: red; }
        .pending { color: orange; }
        table { width: 100%; border-collapse: collapse; background: white; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }
        th { background: #2c3e50; color: white; }
        tr:hover { background: #f9f9f9; }
        .category { background: #ecf0f1; font-weight: bold; }
    </style>
</head>
<body>
    <div class="header">
        <h1>Clarity E2E Test Report</h1>
        <p>Generated: ''' + datetime.now().isoformat() + '''</p>
    </div>
    
    <div class="summary">
        <h2>Test Summary</h2>
        <div class="stat">
            <div class="stat-value">''' + str(summary['total_tests']) + '''</div>
            <div class="stat-label">Total Tests</div>
        </div>
        <div class="stat">
            <div class="stat-value pass">''' + str(summary['passed']) + '''</div>
            <div class="stat-label">Passed</div>
        </div>
        <div class="stat">
            <div class="stat-value fail">''' + str(summary['failed']) + '''</div>
            <div class="stat-label">Failed</div>
        </div>
        <div class="stat">
            <div class="stat-value">''' + f"{summary['success_rate']:.1f}%" + '''</div>
            <div class="stat-label">Success Rate</div>
        </div>
    </div>
    
    <h2>Detailed Results</h2>
    <table>
        <tr>
            <th>Test ID</th>
            <th>Test Name</th>
            <th>Category</th>
            <th>Status</th>
            <th>Duration (ms)</th>
            <th>Message</th>
        </tr>
'''

for result in results:
    status_class = 'pass' if result['status'] == 'PASS' else 'fail' if result['status'] == 'FAIL' else 'pending'
    html += f'''        <tr>
            <td>{result['test_id']}</td>
            <td>{result['test_name']}</td>
            <td>{result['category']}</td>
            <td class="{status_class}">{result['status']}</td>
            <td>{result['duration_ms']:.0f}</td>
            <td>{result['message']}</td>
        </tr>
'''

html += '''    </table>
</body>
</html>
'''

with open("$report_file", "w") as f:
    f.write(html)

print(f"Report saved to: $report_file")
EOF
    
    print_success "HTML report generated: $report_file"
}

# ============================================================================
# Main Execution
# ============================================================================

main() {
    print_header "CLARITY E2E TEST SUITE - 30 TEST CASES"
    
    # Pre-flight checks
    check_prerequisites
    
    # Setup
    setup_test_environment
    
    # Run tests
    if ! run_tests; then
        print_error "Test execution failed"
        exit 1
    fi
    
    # Analyze results
    analyze_results
    test_status=$?
    
    # Generate report
    generate_report
    
    # Stop backend if we started it
    if [ "$AUTO_START_BACKEND" = true ] && [ -f "$LOG_DIR/backend_pid.$$" ]; then
        print_info "Stopping backend (started with --with-backend)..."
        kill "$(cat "$LOG_DIR/backend_pid.$$")" 2>/dev/null || true
        rm -f "$LOG_DIR/backend_pid.$$"
    fi

    # Final message
    print_header "TEST EXECUTION COMPLETE"
    print_info "Results file: $BACKEND_DIR/e2e_test_results.json"
    print_info "Logs directory: $LOG_DIR"
    
    if [ $test_status -eq 0 ]; then
        print_success "All tests completed successfully"
        exit 0
    else
        print_error "Some tests failed"
        exit 1
    fi
}

# Run main function
main "$@"

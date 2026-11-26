import json

def print_table(filename, title):
    data = json.load(open(filename))
    print(f"\n=== {title} ===")
    print(f"{'Stock':<6} {'Conc':<6} {'Rep':<4} {'Orders':<8} {'Rej(400)':<10} {'ConnErr':<9} {'FinalStock':<11} {'Oversold':<9}")
    print("-" * 68)
    for r in data:
        print(f"{r['initial_stock']:<6} {r['concurrency']:<6} {r.get('repetition', 1):<4} {r['db_orders_created']:<8} {r['rejected_requests_http']:<10} {r['connection_errors']:<9} {r['final_stock_db']:<11} {r['oversold_count']:<9}")

if __name__ == '__main__':
    print_table("evals/results/experiment1_real.json", "EXPERIMENT 1: REAL CODE (select_for_update + atomic)")
    print_table("evals/results/experiment2_naive.json", "EXPERIMENT 2: NAIVE BASELINE (read-check-write, no locks)")

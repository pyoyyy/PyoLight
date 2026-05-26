import pandas as pd

def suggest_axes(file_path):
    try:
        if file_path.lower().endswith('.csv'):
            df = pd.read_csv(file_path)
        else:
            df = pd.read_excel(file_path)
        all_cols = df.columns.tolist()
        return all_cols, all_cols
    except Exception as e:
        print(f"error: {e}")
        return [], []


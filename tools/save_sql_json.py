"""execute_sql の結果を保存したファイルから、列 j の JSON 文字列を取り出して report.json に書く。

使い方:
    python3 tools/save_sql_json.py <execute_sql の結果を保存したファイル> report.json

結果が大きい（100KB前後）レポートで、内容を手で写さずに保存するために使う。
結果ファイルは {"result": "...<untrusted-data-…>\\n[{\\"j\\":\\"…\\"}]\\n</untrusted-data-…>..."} の形、
または [{"j": "…"}] そのものの形のどちらでもよい。
"""
import json
import sys


def extract(text):
    try:
        data = json.loads(text)
    except ValueError:
        data = text
    if isinstance(data, dict) and isinstance(data.get("result"), str):
        data = data["result"]
    if isinstance(data, str):
        start, end = data.find("\n[{"), data.rfind("}]")
        if start < 0 or end < 0:
            start = data.find("[{")
        if start < 0 or end < 0:
            raise ValueError("結果の中に行（[{...}]）が見つかりません")
        data = json.loads(data[start:end + 2])
    if isinstance(data, list) and data and isinstance(data[0], dict):
        row = data[0]
        value = row.get("j", next(iter(row.values())))
        if not isinstance(value, str):
            value = json.dumps(value, ensure_ascii=False)
        json.loads(value)  # JSON として読めることを確かめる
        return value
    raise ValueError("結果の形が想定と違います")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as fh:
        j = extract(fh.read())
    with open(sys.argv[2], "w", encoding="utf-8") as fh:
        fh.write(j)
    print(sys.argv[2], len(j), "文字")

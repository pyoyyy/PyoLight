import os
import pandas as pd
import originpro as op
from flask import Flask, render_template, request, jsonify
from werkzeug.utils import secure_filename
import uuid
import datetime
import shutil
import webbrowser
import time
import subprocess
import io
from threading import Timer

from analyst import suggest_axes
from designer import get_3_publication_variants

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FOLDER = os.path.join(BASE_DIR, 'output')
STATIC_FOLDER = os.path.join(BASE_DIR, 'static')
TEMP_FOLDER = os.path.join(BASE_DIR, 'temp_working')

for folder in [OUTPUT_FOLDER, STATIC_FOLDER, TEMP_FOLDER]:
    os.makedirs(folder, exist_ok=True)

current_session = {}

def kill_origin_force():
    try:
        subprocess.run(['taskkill', '/F', '/IM', 'Origin.exe', '/T'], capture_output=True, shell=True)
        time.sleep(2)
    except:
        pass

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze_file():
    try:
        if 'file' not in request.files: return jsonify({'error': 'No file'}), 400
        file = request.files['file']
        filename = secure_filename(file.filename)
        file_bytes = file.read()
        df = pd.read_csv(io.BytesIO(file_bytes)) if filename.lower().endswith('.csv') else pd.read_excel(io.BytesIO(file_bytes))
        all_cols = df.columns.tolist()
        session_id = uuid.uuid4().hex[:8]
        current_session[session_id] = {'df': df, 'filename': filename, 'x_list': all_cols, 'y_list': all_cols}
        return jsonify({'session_id': session_id, 'x_list': all_cols, 'y_list': all_cols})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/generate', methods=['POST'])
def generate_plot():
    data = request.json
    session_id = data.get('session_id')
    plot_pairs = data.get('pairs', [])
    g = data.get('globals', {}) # 글로벌 설정 가져오기
    
    print(f"\n[DEBUG] 수신된 글로벌 설정: {g}") # 콘솔 확인용
    
    sess = current_session.get(session_id)
    if not sess: return jsonify({'error': 'Session expired'}), 400
    
    try:
        series_configs = []
        for p in plot_pairs:
            l_req = str(p.get('line_req', '')).upper()
            s_req = str(p.get('symbol_req', '')).upper()
            no_line = any(x in l_req for x in ["X", "NONE", "없음"])
            no_sym = any(x in s_req for x in ["X", "NONE", "없음"])
            p_type_idx = 202
            if no_line: p_type_idx = 201
            elif no_sym: p_type_idx = 200
            
            # 심볼 인덱스 매핑 (사용자 요청 기반)
            s_idx = 2 # 기본 원
            if any(x in s_req for x in ["사각형", "SQUARE", "네모"]): s_idx = 1
            elif any(x in s_req for x in ["삼각형", "TRIANGLE", "세모"]): s_idx = 3
            elif any(x in s_req for x in ["역삼각형", "DOWN TRIANGLE"]): s_idx = 4
            elif any(x in s_req for x in ["다이아몬드", "DIAMOND"]): s_idx = 5
            elif any(x in s_req for x in ["육각형", "HEXAGON"]): s_idx = 12

            series_configs.append({
                "p_type_idx": p_type_idx,
                "is_spline": ("SMOOTH" in l_req or "곡선" in l_req),
                "is_dash": ("DASH" in l_req or "파선" in l_req),
                "user_color": p.get('color_req'),
                "user_symbol": s_idx
            })

        USER_PALETTE = ['#2563eb', '#dc2626', '#059669', '#d97706', '#7c3aed', '#db2777', '#000000']
        user_variant = {"name": "사용자 지정 디자인", "reason": "사용자 선택 설정", "styles": []}
        for i, config in enumerate(series_configs):
            user_variant["styles"].append({
                "color": config['user_color'] if config['user_color'] and len(config['user_color']) > 3 else USER_PALETTE[i % len(USER_PALETTE)],
                "symbol": config['user_symbol']
            })

        ai_variants = get_3_publication_variants(plot_pairs)
        all_variants = [user_variant] + ai_variants
        variant_results = []

        print("[DEBUG] Origin 종료 시도 중...")
        kill_origin_force()
        print("[DEBUG] Origin 실행 중...")
        op.set_show(True)
        time.sleep(1)

        for idx, var in enumerate(all_variants):
            print(f"[DEBUG] 시안 생성 중: {var['name']} ({idx+1}/{len(all_variants)})")
            op.new()
            wks = op.new_sheet()
            wks.from_df(sess['df'])
            graph = op.new_graph()
            gl = graph[0]
            
            for i, pair in enumerate(plot_pairs):
                if i >= len(var['styles']): break
                style = var['styles'][i]
                config = series_configs[i]
                
                print(f"  - 플롯 추가: {pair['y']} vs {pair['x']}")
                plot = gl.add_plot(wks, coly=pair['y'], colx=pair['x'], type=config['p_type_idx'])
                if plot:
                    plot.color = style['color']
                    if config['p_type_idx'] in [200, 202]:
                        plot.line_width = 2.0
                        plot.set_int('connect', 3 if config['is_spline'] else 1)
                        if config['is_dash']: plot.set_int('line.style', 1)
                    if config['p_type_idx'] in [201, 202]:
                        try:
                            s_idx = int(style.get('symbol', 2))
                            plot.set_int('symbol.kind', s_idx)
                            plot.set_int('symbol.size', 10)
                        except:
                            plot.set_int('symbol.kind', 2)

            # --- [강력한 글로벌 설정 적용 로직] ---
            gl.rescale()
            
            # 1. 축 제목
            if g.get('x_title'): gl.set_str('xb.text', g['x_title'])
            if g.get('y_title'): gl.set_str('yl.text', g['y_title'])
            
            # 2. 축 범위
            try:
                if g.get('x_min'): gl.set_float('x.from', float(g['x_min']))
                if g.get('x_max'): gl.set_float('x.to', float(g['x_max']))
                if g.get('y_min'): gl.set_float('y.from', float(g['y_min']))
                if g.get('y_max'): gl.set_float('y.to', float(g['y_max']))
            except: pass

            # 3. 범례
            legend = gl.label('Legend')
            l_pos = g.get('legend_pos', 'TopRight')
            if l_pos == 'None':
                if legend: legend.remove()
            elif legend:
                if l_pos == 'TopLeft': legend.left = 500; legend.top = 500
                elif l_pos == 'BottomRight': legend.left = 7500; legend.top = 8000
                elif l_pos == 'BottomLeft': legend.left = 500; legend.top = 8000

            img_filename = f"v_{session_id}_{idx}.png"
            img_path = os.path.join(STATIC_FOLDER, img_filename)
            prj_path = os.path.join(TEMP_FOLDER, f"p_{session_id}_{idx}.opju")
            
            print(f"  - 이미지 저장 중: {img_filename}")
            graph.save_fig(img_path)
            op.save(prj_path)
            
            variant_results.append({
                'id': idx, 'name': var['name'], 'reason': var['reason'],
                'img_url': f'/static/{img_filename}', 'prj_path': prj_path
            })
        
        print(f"[DEBUG] 모든 시안 생성 완료 ({len(variant_results)}개)")
        sess['variants'] = variant_results
        return jsonify({'status': 'PASS', 'variants': variant_results})
    except Exception as e:
        print(f"[FATAL ERROR] {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/approve', methods=['POST'])
def approve_result():
    try:
        data = request.json
        sess = current_session.get(data.get('session_id'))
        selected = sess['variants'][int(data.get('variant_id', 0))]
        final_dir = os.path.join(OUTPUT_FOLDER, f"Result_{datetime.datetime.now().strftime('%H%M%S')}")
        os.makedirs(final_dir, exist_ok=True)
        shutil.copy(selected['prj_path'], os.path.join(final_dir, "project.opju"))
        shutil.copy(os.path.join(STATIC_FOLDER, selected['img_url'].split('/')[-1]), os.path.join(final_dir, "plot.png"))
        kill_origin_force()
        return jsonify({'message': f'저장 완료: {final_dir}'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    Timer(1, lambda: webbrowser.open("http://127.0.0.1:5001")).start()
    app.run(host='127.0.0.1', port=5001, debug=False, threaded=False)

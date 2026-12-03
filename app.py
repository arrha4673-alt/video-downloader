from flask import Flask, render_template, request, send_file, after_this_request
import yt_dlp
import requests
import os
import uuid
import json
from datetime import datetime

app = Flask(__name__)
HISTORY_FILE = "history.json"
COOKIE_FILE = "cookies.txt"


def get_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_history(url):
    history = get_history()
    history = [item for item in history if item.get("url") != url]
    now = datetime.now().strftime("%I:%M %p")
    history.insert(0, {"url": url, "time": now})
    history = history[:10]
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f)


def build_history_html():
    history = get_history()
    if not history:
        items_html = '<div style="color: #71717a; font-size: 13px; padding: 8px 0;">No recent downloads yet.</div>'
    else:
        items_html = ""
        for item in history:
            u = item.get("url", "")
            t = item.get("time", "")
            items_html += f'''
            <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 8px 10px; background: rgba(255,255,255,0.03); border-radius: 8px;">
                <div style="min-width: 0; flex: 1;">
                    <div style="color: #f4f4f5; font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">{u}</div>
                    <div style="color: #71717a; font-size: 11px;">{t}</div>
                </div>
                <span onclick="const inp = document.querySelector('input[name=url], input[type=url], input[type=text]'); if(inp){{ inp.value = '{u}'; inp.focus(); }}" style="cursor: pointer; color: #a1a1aa; font-size: 12px; padding: 4px 8px; border: 1px solid rgba(255,255,255,0.1); border-radius: 6px;">Use</span>
            </div>
            '''

    return f'''
    <div style="max-width: 540px; margin: 16px auto; padding: 14px; border-radius: 12px; background: #141417; border: 1px solid rgba(255,255,255,0.08); font-family: system-ui, sans-serif;">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
            <span style="font-size: 13px; font-weight: 600; color: #e4e4e7;">Recent Downloads</span>
            <a href="/clear-history" style="color: #a1a1aa; font-size: 12px; text-decoration: none;">Clear</a>
        </div>
        <div style="display: flex; flex-direction: column; gap: 6px;">
            {items_html}
        </div>
    </div>
    '''


@app.route('/')
def home():
    html = render_template('index.html')
    html = html.replace('FrameDrop', 'Aung Thu Myat')
    widget = build_history_html()
    if '</footer>' in html:
        return html.replace('</footer>', widget + '</footer>')
    if '</body>' in html:
        return html.replace('</body>', widget + '</body>')
    return html + widget


@app.route('/clear-history')
def clear_history():
    if os.path.exists(HISTORY_FILE):
        os.remove(HISTORY_FILE)
    return '<script>window.location.href="/";</script>'


@app.route('/download', methods=['POST'])
def download():
    video_url = request.form.get('url', '').strip()
    if not video_url and request.is_json:
        video_url = (request.json.get('url') or '').strip()
    if not video_url:
        return "Link ထည့်ပေးပါဦး!", 400

    save_history(video_url)
    file_id = str(uuid.uuid4())[:8]

    # 1. TikTok အတွက် TikWM API အရင်စမ်းမည်
    if 'tiktok.com' in video_url.lower():
        try:
            api_url = "https://www.tikwm.com/api/"
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            resp = requests.post(api_url, data={"url": video_url, "hd": 1}, headers=headers, timeout=20)
            if resp.status_code == 200:
                res = resp.json()
                if res.get('code') == 0 and res.get('data'):
                    mp4_url = res['data'].get('hdplay') or res['data'].get('play')
                    if mp4_url:
                        filename = f"/tmp/tiktok_{file_id}.mp4"
                        video_data = requests.get(mp4_url, headers=headers, timeout=30).content
                        with open(filename, 'wb') as f:
                            f.write(video_data)

                        @after_this_request
                        def remove_tiktok(response):
                            try:
                                if os.path.exists(filename):
                                    os.remove(filename)
                            except Exception:
                                pass
                            return response

                        return send_file(filename, as_attachment=True, download_name=f"tiktok_{file_id}.mp4")
        except Exception:
            pass

    # 2. YouTube Fallback TikTok နှင့် တခြားလင့်ခ်များအတွက် yt-dlp
    output_template = f"/tmp/video_{file_id}.%(ext)s"
    ydl_opts = {
         "cookiefile": "cookies.txt",
        "format": "best",
        "noplaylist": True,
        "outtmpl": output_template,
        "extractor_args": {
            "youtube": {
                "player_client": ["android", "web"],
            }
        },
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    }
    if os.path.exists(COOKIE_FILE) and os.path.getsize(COOKIE_FILE) > 0:
        ydl_opts["cookiefile"] = COOKIE_FILE

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=True)
            filename = ydl.prepare_filename(info)

        @after_this_request
        def remove_file(response):
            try:
                if filename and os.path.exists(filename):
                    os.remove(filename)
            except Exception:
                pass
            return response

        return send_file(filename, as_attachment=True)
    except Exception as e:
        return f"Error: {str(e)}", 400


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000)
            

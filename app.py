@app.route('/download', methods=['POST'])
def download():
    video_url = request.form.get('url', '').strip()
    if not video_url and request.is_json:
        video_url = request.json.get('url', '').strip()
    if not video_url:
        return "Link ထည့်ပေးပါဦး!", 400

    save_history(video_url)
    file_id = str(uuid.uuid4())[:8]

    # 1. TikTok အတွက် TikWM API အရင်စမ်းမည် (JSON မဟုတ်ရင် / Error တက်ရင် yt-dlp ဆက်စမ်းမည်)
    if 'tiktok.com' in video_url.lower():
        try:
            api_url = "https://www.tikwm.com/api/"
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            resp = requests.post(api_url, data={'url': video_url, 'hd': 1}, headers=headers, timeout=15)
            if resp.status_code == 200 and resp.text.strip():
                res = resp.json()
                if res.get('code') == 0 and res.get('data', {}).get('play'):
                    mp4_url = res['data']['play']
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

    # 2. YouTube၊ Fallback TikTok နှင့် တခြားလင့်ခ်များအတွက် yt-dlp
    output_template = f"/tmp/video_{file_id}.%(ext)s"
    ydl_opts = {
        'format': 'best[ext=mp4]/best',
        'outtmpl': output_template,
        'noplaylist': True,
        'quiet': True,
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    }

    if os.path.exists(COOKIE_FILE) and os.path.getsize(COOKIE_FILE) > 0:
        ydl_opts['cookiefile'] = COOKIE_FILE

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=True)
            filename = ydl.prepare_filename(info)

        @after_this_request
        def remove_file(response):
            try:
                if os.path.exists(filename):
                    os.remove(filename)
            except Exception:
                pass
            return response

        return send_file(filename, as_attachment=True)
    except Exception as e:
        return f"Error: {str(e)}", 400

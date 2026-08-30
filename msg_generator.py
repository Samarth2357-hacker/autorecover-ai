import os
import json
from openai import OpenAI

class MsgEngine:
    # quickly map rzp codes to broad buckets
    @staticmethod
    def figure_out_error(err_code, err_desc):
        dump = str(err_code + " " + err_desc).upper()
        if "INSUFFICIENT" in dump or "LOW_BALANCE" in dump: return "BROKE"
        if "TIMEOUT" in dump or "AUTH" in dump: return "TIMEOUT"
        if "MANDATE" in dump or "EXPIRED" in dump: return "BAD_MANDATE"
        return "UNKNOWN"

    # fixes ai limit con - tries real ai, falls back to templates if it fails
    @staticmethod
    def craft_whatsapp(name, val, tier, issue, lang, link):
        short_name = name.split()[0]
        
        # attempt actual generative ai call
        ai_key = os.getenv("OPENAI_KEY")
        if ai_key:
            try:
                bot = OpenAI(api_key=ai_key)
                sys_prompt = f"write a 1 sentence whatsapp ping in {'hinglish' if lang == 'hi' else 'english'} for {short_name}. their rs.{val} sub for {tier} failed due to {issue}. drop this link to fix: {link}. return json format with 'text' key."
                
                resp = bot.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role": "user", "content": sys_prompt}],
                    response_format={"type": "json_object"}
                )
                return {"type": "WA", "text": json.loads(resp.choices[0].message.content)["text"]}
            except Exception:
                pass # fail silently and drop to templates below
        
        # solid fallback so code never crashes in production
        if lang == "hi":
            if issue == "BROKE":
                txt = f"Hey {short_name}, Rs.{val} ka {tier} payment fail hua (low balance). Hum kal fir check karenge, ya direct yaha pay karo: {link}"
            else:
                txt = f"Hi {short_name}, bank issue ke wajah se {tier} ruk gaya. Is link se turant clear karo: {link}"
        else:
            if issue == "BROKE":
                txt = f"Hi {short_name}, we couldn't charge Rs.{val} for {tier}. We'll auto-retry tomorrow, or clear it here: {link}"
            else:
                txt = f"Hey {short_name}, your {tier} renewal failed at the bank. Complete it securely here: {link}"

        return {"type": "WA", "text": txt}
"""Una tantum (solo sviluppo): genera con AI le fotografie originali dei siti dimostrativi e le salva in scripts/demo_assets/*.webp.
Le immagini generate vengono poi caricate da demo_sites_seed.py; in produzione non serve rieseguire questo script."""
import io, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import requests
from PIL import Image
from dotenv import load_dotenv

load_dotenv('/app/backend/.env')
KEY = os.environ['EMERGENT_LLM_KEY']
# Fal Universal Key: sola inferenza in coda tramite il proxy Emergent.
BASE = os.environ.get('INTEGRATION_PROXY_URL', 'https://integrations.emergentagent.com').rstrip('/') + '/api/v1/fal'
H = {'Authorization': f'Bearer {KEY}', 'Content-Type': 'application/json'}
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'demo_assets')
STYLE = ('Professional sports event photography, photorealistic, natural light, shallow depth of field, shot on full-frame camera, '
         'European city setting with porticoes and terracotta historic buildings. No readable text, no logos, no brand names, plain race bibs without numbers, no watermark.')
W, S = {'width': 1920, 'height': 1080}, {'width': 1440, 'height': 1080}
P = {
    'org_hero': (W, 'Wide shot of a large group of amateur runners of mixed ages running together down a broad city avenue at golden hour, seen from the front, joyful faces'),
    'bcr_hero': (W, 'Mass start of a city road race at early morning, hundreds of runners filling a historic square, low angle from the start line, energy and motion, cool morning light'),
    'cover_summer-run': (W, 'Evening summer run through a green city park at sunset, runners in light t-shirts on a tree-lined path, warm orange sky'),
    'cover_half-marathon': (W, 'Autumn half marathon, pack of focused runners on a wide boulevard lined with trees with yellow leaves, overcast soft light'),
    'cover_christmas-run': (W, 'Festive winter charity run, happy runners wearing red Santa hats running through a decorated city street with warm christmas lights at dusk'),
    'course_hm': (S, 'Small group of trained runners on a long straight city boulevard during a half marathon, side tracking shot, morning light'),
    'course_cr': (S, 'Runners passing under historic arcades in a narrow old town street during a 10 km city race, dynamic motion'),
    'course_fr': (S, 'Families with children and a stroller jogging and walking together in a city park during a fun run, smiling, relaxed atmosphere'),
    'gal0': (S, 'Runners lined up behind an inflatable start arch seconds before the start, raised hands, anticipation'),
    'gal1': (S, 'Three runners mid-stride along a riverside city course, focused expressions, medium telephoto'),
    'gal2': (S, 'A woman runner crossing the finish line with arms raised in joy, finish arch and blurred crowd behind'),
    'gal3': (S, 'Close-up of finisher medals with coloured ribbons hanging in a row on a rack, bokeh background'),
    'gal4': (S, 'Race organising staff in matching navy jackets with radios and clipboards coordinating near the finish area'),
    'gal5': (S, 'Smiling volunteers in orange t-shirts standing together along the race course, cheering'),
    'gal6': (S, 'Volunteers handing paper cups of water to passing runners at an aid station table'),
    'gal7': (S, 'Race expo village with white gazebos and people collecting race packs in a city square'),
    'gal8': (S, 'Cheering spectators of all ages behind barriers along a city street clapping for runners'),
    'gal9': (S, 'Awards ceremony, three happy athletes on a podium holding trophies, outdoor stage in a square'),
    'gal10': (S, 'Workers setting up barriers and an inflatable arch at dawn in an empty city square before a race'),
    'gal11': (S, 'Aerial view of a historic Italian city centre with red roofs and medieval towers at sunrise, runners visible as a thin stream on a street'),
    'news0': (S, 'Flat lay of a paper wall calendar, running shoes and a stopwatch on a wooden desk, planning a race season'),
    'news1': (S, 'Hands holding a folded paper city map with a highlighted route, runners blurred in the background on a street'),
    'news2': (S, 'Group of diverse volunteers of different ages putting their hands together in a circle, outdoors, teamwork'),
    'news3': (S, 'Reusable cups and recycling bins at an eco-friendly race refreshment point in a park, runners in soft focus'),
    'bcr_gal0': (S, 'Runners warming up and stretching in a historic square before a morning race'),
    'bcr_gal1': (S, 'Runner pinning a blank race bib to a technical shirt, close-up of hands'),
    'bcr_gal2': (S, 'Pack of runners turning a corner in a medieval old town street, cobblestones, spectators'),
    'bcr_gal3': (S, 'Two friends hugging and laughing after finishing a race, wearing medals'),
    'bcr_gal4': (S, 'Bag deposit tent with volunteers storing numbered sport bags on shelves at a running event'),
    'bcr_gal5': (S, 'Children high-fiving runners from the roadside during a city race'),
}


def gen(item):
    key, (size, prompt) = item; path = os.path.join(OUT, key + '.webp')
    if os.path.exists(path):
        return key, 'presente'
    try:
        r = requests.post(BASE + '/proxy', headers={**H, 'X-Fal-Target-Url': 'https://queue.fal.run/fal-ai/flux-2'}, timeout=60,
                          json={'prompt': f'{prompt}. {STYLE}', 'image_size': size, 'output_format': 'jpeg', 'num_images': 1})
        r.raise_for_status(); sub = r.json(); end = time.time() + 240
        while time.time() < end:
            st = requests.get(sub['status_url'], headers=H, timeout=30).json(); s = (st.get('status') or '').upper()
            if s in ('COMPLETED', 'OK'):
                url = requests.get(sub['response_url'], headers=H, timeout=60).json()['images'][0]['url']
                im = Image.open(io.BytesIO(requests.get(url, timeout=60).content)).convert('RGB'); im.thumbnail((1920, 1440)); im.save(path, 'WEBP', quality=78)
                return key, f'ok {os.path.getsize(path) // 1024} KB'
            if s in ('FAILED', 'CANCELLED', 'ERROR'):
                return key, 'ERRORE ' + s
            time.sleep(2)
        return key, 'ERRORE tempo scaduto'
    except Exception as e:
        return key, f'ERRORE {e}'


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True); only = sys.argv[1:]
    with ThreadPoolExecutor(8) as ex:
        for k, res in ex.map(gen, [i for i in P.items() if not only or i[0] in only]):
            print(k, res, flush=True)

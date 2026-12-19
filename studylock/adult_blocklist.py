"""Common adult / NSFW domain patterns for the Ban adult content toggle."""

# Domains only (no scheme). Kept deliberately common; not exhaustive.
ADULT_DOMAINS = [
    "pornhub.com",
    "www.pornhub.com",
    "xvideos.com",
    "www.xvideos.com",
    "xnxx.com",
    "www.xnxx.com",
    "xhamster.com",
    "www.xhamster.com",
    "redtube.com",
    "www.redtube.com",
    "youporn.com",
    "www.youporn.com",
    "spankbang.com",
    "www.spankbang.com",
    "onlyfans.com",
    "www.onlyfans.com",
    "chaturbate.com",
    "www.chaturbate.com",
    "stripchat.com",
    "www.stripchat.com",
    "bongacams.com",
    "www.bongacams.com",
    "livejasmin.com",
    "www.livejasmin.com",
    "porn.com",
    "www.porn.com",
    "sex.com",
    "www.sex.com",
    "adultfriendfinder.com",
    "www.adultfriendfinder.com",
    "brazzers.com",
    "www.brazzers.com",
    "bangbros.com",
    "www.bangbros.com",
    "nhentai.net",
    "www.nhentai.net",
    "rule34.xxx",
    "www.rule34.xxx",
    "gelbooru.com",
    "www.gelbooru.com",
    "hanime.tv",
    "www.hanime.tv",
    "missav.com",
    "www.missav.com",
    "jable.tv",
    "www.jable.tv",
    "eporner.com",
    "www.eporner.com",
    "dmm.co.jp",
    "www.dmm.co.jp",
]


def adult_hosts_lines() -> list[str]:
    lines = []
    for d in ADULT_DOMAINS:
        d = d.strip().lower()
        if not d:
            continue
        lines.append(f"127.0.0.1 {d}")
        if not d.startswith("www."):
            lines.append(f"127.0.0.1 www.{d}")
    return lines

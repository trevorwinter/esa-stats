# EverySportsAnime stats banner

Auto-updating banner for the [EverySportsAnime](https://myanimelist.net/profile/EverySportsAnime) MyAnimeList profile.

Every morning GitHub Actions pulls the public anime list, counts Completed entries in the Sports, Boys Love and Girls Love genres, compares them with how many anime MAL lists in each genre, and redraws `stats.png`.

## Files

- `make_stats.py`: builds `stats.png`. Settings (title, genres, bar colors, which statuses count as watched) are at the top.
- `art/header.html`: the title banner art, drawn to `header.png`.
- `art/bg.html`: the patterned background behind the stats, drawn to `bg.png`.
- `.github/workflows/update-stats.yml`: the daily job. Run it by hand from the Actions tab with **Run workflow**.

## MAL BBCode

```
[center][img]https://raw.githubusercontent.com/trevorwinter/esa-stats/main/header.png[/img]

[img]https://raw.githubusercontent.com/trevorwinter/esa-stats/main/stats.png[/img][/center]
```

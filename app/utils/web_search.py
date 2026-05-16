def search_web(query, max_results=4):
    """Return simple external search results using the optional ddgs package."""
    if not query:
        return []

    try:
        from ddgs import DDGS
    except Exception:
        return []

    try:
        with DDGS() as ddgs:
            results = ddgs.text(query, max_results=max_results)
            return [_normalize_result(item) for item in results][:max_results]
    except TypeError:
        try:
            with DDGS() as ddgs:
                results = []
                for index, item in enumerate(ddgs.text(query)):
                    if index >= max_results:
                        break
                    results.append(_normalize_result(item))
                return results
        except Exception:
            return []
    except Exception:
        return []


def _normalize_result(item):
    return {
        'title': str(item.get('title') or '').strip(),
        'url': str(item.get('href') or item.get('url') or '').strip(),
        'snippet': str(item.get('body') or item.get('snippet') or '').strip(),
    }

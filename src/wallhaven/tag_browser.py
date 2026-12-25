"""离线二级分类与下载关键词。Wallhaven 的分类编号不能作为精确标签 ID。"""
import json
from pathlib import Path


CATALOG = json.loads((Path(__file__).with_name("web") / "tag_categories.json").read_text(encoding="utf-8"))
QUERIES = {item["id"]: item["query"] for parent in CATALOG for item in parent["children"]}


def category_queries(ids):
    """以目录为唯一映射来源，禁止一级分类、重复或未知编号。"""
    if (not isinstance(ids, list)
            or any(type(key) is not int or key not in QUERIES for key in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("二级分类无效或重复，请重新选择")
    return [QUERIES[key] for key in ids]

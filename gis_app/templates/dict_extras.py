from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """从字典中获取键对应的值，用于模板"""
    return dictionary.get(key) if dictionary else None
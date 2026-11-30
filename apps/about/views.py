from django.shortcuts import render

from . import content


def about(request):
    return render(request, "about/about.html", {
        "mission_en": content.MISSION_EN,
        "mission_rw": content.MISSION_RW,
        "vision_en": content.VISION_EN,
        "vision_rw": content.VISION_RW,
        "timeline": content.TIMELINE,
        "beliefs": content.PILLARS,
        "mountains": content.MOUNTAINS,
    })

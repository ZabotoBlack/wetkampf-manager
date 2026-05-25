import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Score


logger = logging.getLogger(__name__)


@receiver(post_save, sender=Score)
def broadcast_score(sender, instance, **kwargs):
    layer = get_channel_layer()
    if layer is None:
        return
    payload = {
        "type": "rankings.update",
        "payload": {
            "gymnast_id": instance.gymnast_id,
            "apparatus": instance.apparatus,
            "final_score": (
                float(instance.final_score)
                if instance.final_score is not None
                else None
            ),
        },
    }
    try:
        async_to_sync(layer.group_send)("rankings", payload)
    except Exception:
        logger.exception("Failed to broadcast rankings.update for Score %s", instance.pk)

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Score


@receiver(post_save, sender=Score)
def broadcast_score(sender, instance, **kwargs):
    layer = get_channel_layer()
    if layer is None:
        return
    async_to_sync(layer.group_send)("rankings", {
        "type": "rankings.update",
        "payload": {
            "gymnast_id": instance.gymnast_id,
            "apparatus": instance.apparatus,
            "final_score": float(instance.final_score),
        },
    })

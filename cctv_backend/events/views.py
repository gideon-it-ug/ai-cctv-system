from rest_framework import viewsets, generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .models import Event, Camera, DeviceToken
from .notifications import notify_event_async
from .serializers import (
    EventSerializer,
    CameraSerializer,
    RegisterSerializer,
    UserSerializer,
)


class EventViewSet(viewsets.ModelViewSet):
    queryset = Event.objects.all()
    serializer_class = EventSerializer
    permission_classes = [AllowAny]  # detector posts without login; lock down in the security phase

    def perform_create(self, serializer):
        event = serializer.save()
        image_url = None
        if event.image:
            image_url = self.request.build_absolute_uri(event.image.url)
        notify_event_async(event, image_url)


class CameraViewSet(viewsets.ModelViewSet):
    queryset = Camera.objects.all()
    serializer_class = CameraSerializer
    permission_classes = [AllowAny]


@api_view(['POST'])
@permission_classes([AllowAny])
def camera_heartbeat(request):
    name = request.data.get('camera_name', 'Camera 1')
    camera, _ = Camera.objects.get_or_create(name=name)
    camera.save()
    return Response({'status': 'ok', 'camera': name})


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def current_user(request):
    serializer = UserSerializer(request.user)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def register_device(request):
    token = request.data.get('token')
    if not token:
        return Response({'detail': 'token is required'}, status=400)

    DeviceToken.objects.update_or_create(token=token, defaults={'user': request.user})
    return Response({'status': 'registered'})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def unregister_device(request):
    token = request.data.get('token')
    if token:
        DeviceToken.objects.filter(token=token, user=request.user).delete()
    return Response({'status': 'unregistered'})
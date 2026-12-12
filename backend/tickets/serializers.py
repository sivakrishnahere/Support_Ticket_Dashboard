from django.contrib.auth import get_user_model
from rest_framework import serializers
from .models import Ticket, TicketActivity

User = get_user_model()


class UserSummarySerializer(serializers.ModelSerializer):
    """Read-only representation of the signed-in user."""

    class Meta:
        model = User
        fields = ['id', 'username', 'is_staff']
        read_only_fields = ['id', 'username', 'is_staff']


class StaffMemberSerializer(serializers.ModelSerializer):
    """Minimal representation of an eligible support staff assignee."""

    class Meta:
        model = User
        fields = ['id', 'username']
        read_only_fields = ['id', 'username']


class RegisterSerializer(serializers.Serializer):
    """Registers a standard non-staff account."""

    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, min_length=6)

    def validate_username(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Username cannot be blank.')
        if User.objects.filter(username=cleaned).exists():
            raise serializers.ValidationError('A user with this username already exists.')
        return cleaned

    def create(self, validated_data):
        # Always create regular non-staff accounts regardless of any extra fields sent.
        return User.objects.create_user(
            username=validated_data['username'],
            password=validated_data['password'],
            is_staff=False,
            is_superuser=False,
        )


class TicketActivitySerializer(serializers.ModelSerializer):
    """Serializes an activity timeline entry for a ticket."""

    actor_username = serializers.SerializerMethodField()

    class Meta:
        model = TicketActivity
        fields = [
            'id',
            'actor',
            'actor_username',
            'field',
            'old_value',
            'new_value',
            'created_at',
        ]
        read_only_fields = fields

    def get_actor_username(self, obj):
        return obj.actor.username if obj.actor else 'System'


class TicketSerializer(serializers.ModelSerializer):
    """Serializes tickets while keeping creator, initial status, and assignee protected."""

    creator_username = serializers.ReadOnlyField(source='creator.username')
    assignee_username = serializers.SerializerMethodField()

    class Meta:
        model = Ticket
        fields = [
            'id',
            'title',
            'description',
            'priority',
            'status',
            'creator',
            'creator_username',
            'assignee',
            'assignee_username',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'status',
            'creator',
            'creator_username',
            'assignee',
            'assignee_username',
            'created_at',
            'updated_at',
        ]

    def get_assignee_username(self, obj):
        return obj.assignee.username if obj.assignee else None

    def validate_title(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Title cannot be blank.')
        return cleaned

    def validate_description(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Description cannot be blank.')
        return cleaned


class TicketDetailSerializer(TicketSerializer):
    """Includes the chronological activity timeline for a single ticket."""

    activities = TicketActivitySerializer(many=True, read_only=True)

    class Meta(TicketSerializer.Meta):
        fields = TicketSerializer.Meta.fields + ['activities']
        read_only_fields = TicketSerializer.Meta.read_only_fields + ['activities']


class TicketUpdateSerializer(serializers.ModelSerializer):
    """Allows support staff to update ticket status and/or eligible staff assignee."""

    assignee = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_staff=True, is_active=True),
        allow_null=True,
        required=False,
    )

    class Meta:
        model = Ticket
        fields = ['status', 'assignee']

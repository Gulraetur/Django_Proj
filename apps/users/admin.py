from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from .models import User, ClientProfile, ExecutorProfile


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ('id', 'username', 'email', 'first_name', 'last_name', 'role', 'is_staff')
    list_filter = (*DjangoUserAdmin.list_filter, 'role')
    fieldsets = (*DjangoUserAdmin.fieldsets, ('Роль Taskify', {'fields': ('role', 'phone', 'avatar')}))
    add_fieldsets = (*DjangoUserAdmin.add_fieldsets, ('Роль Taskify', {'fields': ('role',)}))
    search_fields = ('username', 'email')


@admin.register(ClientProfile)
class ClientProfileAdmin(admin.ModelAdmin):
    list_display = ('id', 'user_username', 'created_at')
    list_select_related = ('user',)

    def user_username(self, obj):
        return obj.user.username
    user_username.short_description = 'Заказчик'


@admin.register(ExecutorProfile)
class ExecutorProfileAdmin(admin.ModelAdmin):
    list_display = ('id', 'user_username', 'created_at')
    list_select_related = ('user',)

    def user_username(self, obj):
        return obj.user.username
    user_username.short_description = 'Исполнитель'

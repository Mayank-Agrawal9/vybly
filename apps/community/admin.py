from django.contrib import admin

from apps.community.models import Post, PostCategory, PostComment, PostImage, PostLike, PostShare


@admin.register(PostCategory)
class PostCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order", "is_active")
    prepopulated_fields = {"slug": ("name",)}


class PostImageInline(admin.TabularInline):
    model = PostImage
    extra = 0


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = (
        "post_type",
        "title",
        "author",
        "city",
        "is_promotional",
        "moderation_status",
        "created_at",
    )
    list_filter = ("post_type", "moderation_status", "is_promotional", "city")
    search_fields = ("title", "content", "author__mobile_number")
    inlines = [PostImageInline]


admin.site.register(PostComment)
admin.site.register(PostLike)
admin.site.register(PostShare)

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import CartView, CategoryViewSet, ProductViewSet, OrderViewSet, RegistrationView

router = DefaultRouter()
router.register(r'categories', CategoryViewSet, basename='category')
router.register(r'products', ProductViewSet, basename='product')
router.register(r'orders', OrderViewSet, basename='order')

urlpatterns = [
    path('auth/jwt/token/', TokenObtainPairView.as_view(), name='jwt_obtain_pair'),
    path('auth/jwt/refresh/', TokenRefreshView.as_view(), name='jwt_refresh_token'),
    path('auth/register/', RegistrationView.as_view(), name='register'),
    path('cart/', CartView.as_view(), name='cart-add'),
    path('', include(router.urls)),
]
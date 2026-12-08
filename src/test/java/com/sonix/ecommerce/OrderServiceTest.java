package com.sonix.ecommerce;

import com.sonix.ecommerce.model.ProductOrder;
import com.sonix.ecommerce.repository.OrderRepository;
import com.sonix.ecommerce.service.OrderService;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

import java.security.NoSuchAlgorithmException;

import static org.junit.jupiter.api.Assertions.*;

class OrderServiceTest {

    @Test
    void testPlaceOrderCalculatesTotal() {
        OrderRepository mockRepo = Mockito.mock(OrderRepository.class);
        OrderService service = new OrderService(mockRepo);

        ProductOrder order = service.placeOrder("buyer@example.com", "LAPTOP-01", 2, 500.0);

        assertEquals(1000.0, order.getTotalAmount());
        assertEquals("CONFIRMED", order.getStatus());
        Mockito.verify(mockRepo, Mockito.times(1)).saveOrder(Mockito.any(ProductOrder.class));
    }

    @Test
    void testGenerateReceiptHashNotEmpty() throws NoSuchAlgorithmException {
        OrderRepository mockRepo = Mockito.mock(OrderRepository.class);
        OrderService service = new OrderService(mockRepo);

        String hash = service.generateReceiptHash("ORD-2026-001");
        assertNotNull(hash);
        assertFalse(hash.isBlank());
    }
}

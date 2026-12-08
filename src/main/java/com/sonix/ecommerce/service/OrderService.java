package com.sonix.ecommerce.service;

import com.sonix.ecommerce.model.ProductOrder;
import com.sonix.ecommerce.repository.OrderRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import java.util.List;

@Service
public class OrderService {

    private static final Logger LOGGER = LoggerFactory.getLogger(OrderService.class);
    private final OrderRepository orderRepository;

    public OrderService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    public ProductOrder placeOrder(String customerEmail, String productCode, int quantity, double unitPrice) {
        LOGGER.info("Placing order for customer: {}", customerEmail);

        double total = quantity * unitPrice;
        ProductOrder order = new ProductOrder(customerEmail, productCode, quantity, total, "CONFIRMED");
        orderRepository.saveOrder(order);
        return order;
    }

    public List<ProductOrder> getOrdersForCustomer(String customerEmail) {
        return orderRepository.findOrdersByCustomerEmail(customerEmail);
    }

    public String generateReceiptHash(String orderReference) throws NoSuchAlgorithmException {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] digest = md.digest(orderReference.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest);
    }
}

-- =====================================================================
-- ElectroX - Estructura de la base de datos (MySQL 8.4)
-- Proyecto formativo ADSO - Santiago Loaiza Ramirez - Ficha 3235904
--
-- Script generado con mysqldump a partir de la base de datos real.
-- Las tablas se crean normalmente con las migraciones de Django
-- (py manage.py migrate); este archivo sirve como documentacion y para
-- crear la estructura directamente en MySQL si se necesita.
-- Solo incluye las tablas del negocio y auth_user (usuarios).
-- =====================================================================

CREATE DATABASE IF NOT EXISTS ElectroX CHARACTER SET utf8mb4;
USE ElectroX;


/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `auth_user` (
  `id` int NOT NULL AUTO_INCREMENT,
  `password` varchar(128) NOT NULL,
  `last_login` datetime(6) DEFAULT NULL,
  `is_superuser` tinyint(1) NOT NULL,
  `username` varchar(150) NOT NULL,
  `first_name` varchar(150) NOT NULL,
  `last_name` varchar(150) NOT NULL,
  `email` varchar(254) NOT NULL,
  `is_staff` tinyint(1) NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `date_joined` datetime(6) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `cupon` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `codigo` varchar(30) NOT NULL,
  `descripcion` varchar(150) NOT NULL,
  `porcentaje` smallint unsigned NOT NULL,
  `activo` tinyint(1) NOT NULL,
  `fecha_fin` date DEFAULT NULL,
  `usos_maximos` int unsigned DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `codigo` (`codigo`),
  CONSTRAINT `cupon_chk_1` CHECK ((`porcentaje` >= 0)),
  CONSTRAINT `cupon_chk_2` CHECK ((`usos_maximos` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `cancion` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `titulo` varchar(150) NOT NULL,
  `artista` varchar(120) NOT NULL,
  `album` varchar(150) NOT NULL,
  `genero` varchar(80) NOT NULL,
  `precio` decimal(10,2) NOT NULL,
  `duracion` bigint NOT NULL,
  `fecha_lanzamiento` date NOT NULL,
  `disponible` tinyint(1) NOT NULL,
  `archivo` varchar(100) NOT NULL,
  `muestra` varchar(100) NOT NULL,
  `portada` varchar(100) NOT NULL,
  `destacada` tinyint(1) NOT NULL,
  `muestra_url` varchar(500) NOT NULL,
  `portada_url` varchar(500) NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `pedido` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `fecha_pedido` datetime(6) NOT NULL,
  `estado` varchar(15) NOT NULL,
  `total` decimal(10,2) NOT NULL,
  `usuario_id` int NOT NULL,
  `descuento` decimal(10,2) NOT NULL,
  `subtotal` decimal(10,2) NOT NULL,
  `cupon_id` bigint DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `pedido_usuario_id_64a44bd6_fk_auth_user_id` (`usuario_id`),
  KEY `pedido_cupon_id_6d097c9d_fk_cupon_id` (`cupon_id`),
  CONSTRAINT `pedido_cupon_id_6d097c9d_fk_cupon_id` FOREIGN KEY (`cupon_id`) REFERENCES `cupon` (`id`),
  CONSTRAINT `pedido_usuario_id_64a44bd6_fk_auth_user_id` FOREIGN KEY (`usuario_id`) REFERENCES `auth_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `detalle_pedido` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `precio_unitario` decimal(10,2) NOT NULL,
  `cancion_id` bigint NOT NULL,
  `pedido_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `detalle_pedido_pedido_id_cancion_id_dc13bc75_uniq` (`pedido_id`,`cancion_id`),
  KEY `detalle_pedido_cancion_id_5b307cec_fk_cancion_id` (`cancion_id`),
  CONSTRAINT `detalle_pedido_cancion_id_5b307cec_fk_cancion_id` FOREIGN KEY (`cancion_id`) REFERENCES `cancion` (`id`),
  CONSTRAINT `detalle_pedido_pedido_id_75d4855e_fk_pedido_id` FOREIGN KEY (`pedido_id`) REFERENCES `pedido` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `playlist` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `nombre` varchar(80) NOT NULL,
  `descripcion` varchar(200) NOT NULL,
  `fecha_creacion` datetime(6) NOT NULL,
  `usuario_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `playlist_nombre_unico_por_usuario` (`usuario_id`,`nombre`),
  CONSTRAINT `playlist_usuario_id_0a7ef446_fk_auth_user_id` FOREIGN KEY (`usuario_id`) REFERENCES `auth_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `playlist_canciones` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `playlist_id` bigint NOT NULL,
  `cancion_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `playlist_canciones_playlist_id_cancion_id_6df9aef4_uniq` (`playlist_id`,`cancion_id`),
  KEY `playlist_canciones_cancion_id_b69d86ea_fk_cancion_id` (`cancion_id`),
  CONSTRAINT `playlist_canciones_cancion_id_b69d86ea_fk_cancion_id` FOREIGN KEY (`cancion_id`) REFERENCES `cancion` (`id`),
  CONSTRAINT `playlist_canciones_playlist_id_a329dbbd_fk_playlist_id` FOREIGN KEY (`playlist_id`) REFERENCES `playlist` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `favorito` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `fecha` datetime(6) NOT NULL,
  `cancion_id` bigint NOT NULL,
  `usuario_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `favorito_unico` (`usuario_id`,`cancion_id`),
  KEY `favorito_cancion_id_412f1fae_fk_cancion_id` (`cancion_id`),
  CONSTRAINT `favorito_cancion_id_412f1fae_fk_cancion_id` FOREIGN KEY (`cancion_id`) REFERENCES `cancion` (`id`),
  CONSTRAINT `favorito_usuario_id_7acf963f_fk_auth_user_id` FOREIGN KEY (`usuario_id`) REFERENCES `auth_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `resena` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `calificacion` smallint unsigned NOT NULL,
  `comentario` longtext NOT NULL,
  `fecha` datetime(6) NOT NULL,
  `cancion_id` bigint NOT NULL,
  `usuario_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `resena_unica_por_usuario` (`usuario_id`,`cancion_id`),
  KEY `resena_cancion_id_a81f1988_fk_cancion_id` (`cancion_id`),
  CONSTRAINT `resena_cancion_id_a81f1988_fk_cancion_id` FOREIGN KEY (`cancion_id`) REFERENCES `cancion` (`id`),
  CONSTRAINT `resena_usuario_id_6ab690cd_fk_auth_user_id` FOREIGN KEY (`usuario_id`) REFERENCES `auth_user` (`id`),
  CONSTRAINT `resena_chk_1` CHECK ((`calificacion` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

